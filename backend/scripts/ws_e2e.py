"""End-to-end check of /ws/voice against a running backend (real Sarvam when SARVAM_API_KEY is set there).

    python scripts/ws_e2e.py speech.pcm [--base http://localhost:8000] [--out reply.wav] [--first-text Odia] [--stop]

speech.pcm = raw PCM16LE, 16 kHz, mono (made with: ffmpeg -i speech.mp3 -f s16le -ac 1 -ar 16000 speech.pcm).
Other formats are converted with ffmpeg when it is installed. Needs httpx and websockets (backend/requirements.txt).

It creates a session, sends one text turn over REST (default "Odia", so the session has a language and is in ISSUE),
then streams the audio in real-time-paced 100 ms frames followed by 1.5 s of silence (or, with --stop, a "stop"
message right after the speech), prints every event with its time, and writes the reply audio to a WAV file.
Times are seconds since the first audio frame was sent.
"""
import argparse
import asyncio
import base64
import json
import subprocess
import sys
import time
import wave
from pathlib import Path

import httpx
from websockets.asyncio.client import connect

FRAME = 3200  # 100 ms of PCM16LE at 16 kHz
BYTES_PER_SECOND = 32000


def load_pcm(path: str) -> bytes:
    if Path(path).suffix in (".pcm", ".raw"):
        return Path(path).read_bytes()
    cmd = ["ffmpeg", "-loglevel", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"]
    return subprocess.run(cmd, check=True, capture_output=True).stdout


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--base", default="http://localhost:8000")
    ap.add_argument("--out", default="reply.wav")
    ap.add_argument("--first-text", default="Odia")
    ap.add_argument("--stop", action="store_true", help="send a stop message instead of trailing silence")
    args = ap.parse_args()

    speech = load_pcm(args.audio)
    audio = speech if args.stop else speech + bytes(int(1.5 * BYTES_PER_SECOND))
    speech_end = len(speech) / BYTES_PER_SECOND

    with httpx.Client(base_url=args.base, timeout=30) as http:
        sid = http.post("/api/session").json()["session_id"]
        first = http.post("/api/turn", data={"session_id": sid, "text": args.first_text}).json()
        print(f"REST turn '{args.first_text}': state={first['state']} language={first['language']}")

    events: list[tuple[float, dict]] = []
    pcm_out = bytearray()
    t0 = time.monotonic()
    done = asyncio.Event()

    async def receive(ws):
        async for raw in ws:
            msg = json.loads(raw)
            events.append((time.monotonic() - t0, msg))
            if msg["type"] == "audio":
                pcm_out.extend(base64.b64decode(msg["pcm"]))
            if msg["type"] in ("audio_end", "reply_audio", "error"):
                done.set()
                return

    ws_url = args.base.replace("http", "ws", 1) + f"/ws/voice?session_id={sid}"
    async with connect(ws_url, max_size=None) as ws:
        rx = asyncio.create_task(receive(ws))
        await ws.send(json.dumps({"type": "start"}))
        while not any(m["type"] in ("listening", "error") for _, m in events):
            await asyncio.sleep(0.01)
        t0 = time.monotonic()  # time zero = first audio frame
        events.clear()
        for i, off in enumerate(range(0, len(audio), FRAME)):
            await asyncio.sleep(max(0, t0 + i * 0.1 - time.monotonic()))
            await ws.send(audio[off:off + FRAME])
            if args.stop and off + FRAME >= len(audio):
                await ws.send(json.dumps({"type": "stop"}))
        try:
            await asyncio.wait_for(done.wait(), 30)
        except TimeoutError:
            print("TIMEOUT waiting for audio_end")
        rx.cancel()

    print("\n  t(s)  event")
    for t, m in events:
        kind, extra = m["type"], ""
        if kind in ("partial", "final"):
            extra = m["text"]
        elif kind == "turn":
            extra = f"state={m['state']} lang={m['language']} error={m['error_code']} reply={m['reply_text']!r}"
        elif kind == "audio_start":
            extra = f"sample_rate={m['sample_rate']}"
        elif kind == "audio":
            extra = f"{len(base64.b64decode(m['pcm']))} bytes"
        elif kind == "error":
            extra = m["error_code"]
        print(f"{t:6.2f}  {kind:12} {extra}")

    def at(kind):
        return next((t for t, m in events if m["type"] == kind), None)

    t_start, t_part, t_final, t_turn, t_audio = at("speech_start"), at("partial"), at("final"), at("turn"), at("audio")
    print("\nlatencies (s)")
    print(f"  speech audio ends at           {speech_end:5.2f}")
    if t_start is not None and t_part is not None:
        print(f"  speech_start -> first partial  {t_part - t_start:5.2f}   (first partial at {t_part:.2f})")
    if t_final is not None:
        print(f"  final after speech end         {t_final - speech_end:5.2f}   (final at {t_final:.2f}"
              + ("" if args.stop else "; VAD waits ~1.0 s of silence first") + ")")
    if t_turn is not None and t_final is not None:
        print(f"  final -> turn (engine)         {t_turn - t_final:5.2f}")
    if t_audio is not None and t_final is not None:
        print(f"  final -> first audio chunk     {t_audio - t_final:5.2f}   (first audio at {t_audio:.2f})")

    if pcm_out:
        with wave.open(args.out, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(24000)
            w.writeframes(bytes(pcm_out))
        print(f"\nwrote {args.out}: {len(pcm_out) / 48000:.1f} s of reply audio")
    return 0 if pcm_out else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

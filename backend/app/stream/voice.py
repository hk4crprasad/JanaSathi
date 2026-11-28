"""/ws/voice: real-time voice between the browser and JanaSathi.

browser PCM16LE 16 kHz mono --> Sarvam realtime STT --> engine (same turn as POST /api/turn) --> Sarvam streaming TTS
--> browser PCM16LE 24 kHz. One listening turn per {"type":"start"}. If anything here fails the browser keeps its
socket and the session state, and can retry or fall back to REST. Never log transcripts, replies or phone numbers.
"""
import asyncio
import base64
import json
import logging
import time
from collections import deque
from contextlib import aclosing

from fastapi import WebSocket
from fastapi.encoders import jsonable_encoder
from starlette.concurrency import run_in_threadpool

from app import config
from app.db import SessionLocal, SessionRow
from app.flow import places
from app.stream import sarvam_ws
from app.tts import get_tts
from app.turn import take_turn

log = logging.getLogger("janasathi.voice")

LISTEN_CAP = 45  # seconds: stop listening even if the browser never sends "stop"
STOP_WAIT = 5  # seconds to wait for Sarvam's final after "stop"
MAX_STARTS_PER_MINUTE = 40
MAX_BUFFERED_FRAMES = 100  # ~10 s of audio that arrives before the STT socket is open


def _session_info(session_id: str):
    """(language, district) of the session, or None."""
    with SessionLocal() as db:
        s = db.get(SessionRow, session_id)
        return None if s is None else (s.language, (s.slots or {}).get("district", {}).get("value"))


def _run_turn(session_id: str, text: str, lang_hint: str | None) -> dict:
    with SessionLocal() as db:
        return take_turn(db, db.get(SessionRow, session_id), text, silence=not text, lang_hint=lang_hint)


class Voice:
    def __init__(self, ws: WebSocket, session_id: str):
        self.ws, self.session_id = ws, session_id
        self.task: asyncio.Task | None = None
        self.stt = None  # sarvam_ws.STTSession while listening
        self.deadline = None  # asyncio.Timeout of the listening loop
        self.pending: list[bytes] | None = None  # audio received while the STT socket is still opening
        self.stopping = False
        self.starts: deque[float] = deque()
        self.lock = asyncio.Lock()

    async def send(self, msg: dict) -> None:
        async with self.lock:
            await self.ws.send_json(jsonable_encoder(msg))

    async def error(self, code: str) -> None:
        await self.send({"type": "error", "error_code": code})

    # ---- messages from the browser

    async def audio(self, pcm: bytes) -> None:
        if self.stt:
            await self.stt.send_pcm(pcm)
        elif self.pending is not None and len(self.pending) < MAX_BUFFERED_FRAMES:
            self.pending.append(pcm)

    async def command(self, raw: str) -> None:
        try:
            kind = json.loads(raw).get("type")
        except (ValueError, AttributeError):
            return
        if kind == "ping":
            await self.send({"type": "pong"})
        elif kind == "start":
            await self.start()
        elif kind == "stop":
            await self.stop()

    async def start(self) -> None:
        now = time.monotonic()
        while self.starts and now - self.starts[0] > 60:
            self.starts.popleft()
        if config.settings.RATE_LIMIT_ENABLED and len(self.starts) >= MAX_STARTS_PER_MINUTE:
            return await self.error("RATE_LIMITED")
        self.starts.append(now)
        await self.cancel()  # barge-in: a new start also stops a reply that is still streaming
        self.pending, self.stopping = [], False
        self.task = asyncio.create_task(self.run())

    async def stop(self) -> None:
        """The user is done speaking: let Sarvam finalize, but wait for it only briefly."""
        self.stopping = True
        if self.stt and self.deadline:
            await self.stt.end()
            self.deadline.reschedule(asyncio.get_running_loop().time() + STOP_WAIT)

    async def cancel(self) -> None:
        if self.task and not self.task.done():
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
        self.task = self.stt = self.pending = None

    # ---- one turn

    async def run(self) -> None:
        try:
            info = await run_in_threadpool(_session_info, self.session_id)
            if info is None:
                return await self.error("SESSION_NOT_FOUND")
            heard = await self.listen(*info)
            if heard is None:
                return
            text, lang_hint = heard
            await self.send({"type": "final", "text": text})
            result = await run_in_threadpool(_run_turn, self.session_id, text, lang_hint)
            await self.send({"type": "turn", **result, "reply_audio": None})
            await self.speak(result["reply_text"], result["language"] or "en")
        except asyncio.CancelledError:
            raise
        except Exception as e:  # keep the socket alive; the exception text may contain user speech, so log only its type
            log.error("voice turn failed: %s", type(e).__name__)
            await self.error("STT_ERROR")

    async def listen(self, language: str | None, district: str | None) -> tuple[str, str | None] | None:
        """Stream the browser's audio to Sarvam until the first non-empty final. None = an error was sent."""
        text, last, lang_hint = "", "", None
        try:
            async with sarvam_ws.stt_session(language, places.keyterms(district)) as stt:
                try:
                    async with asyncio.timeout(LISTEN_CAP) as self.deadline:
                        async for ev in stt:
                            if ev["type"] == "ready":  # session.begin: key and parameters accepted
                                for frame in self.pending or []:
                                    await stt.send_pcm(frame)
                                self.stt, self.pending = stt, None
                                await self.send({"type": "listening"})
                                if self.stopping:  # "stop" arrived while the socket was opening
                                    await self.stop()
                            elif ev["type"] == "speech_start":
                                await self.send({"type": "speech_start"})
                            elif ev["type"] == "partial" and ev["text"] != last:  # Sarvam repeats partials
                                last = ev["text"]
                                await self.send({"type": "partial", "text": last})
                            elif ev["type"] == "final" and ev["text"].strip():
                                text, lang_hint = ev["text"].strip(), ev.get("language")
                                break
                            elif ev["type"] == "error":
                                raise sarvam_ws.StreamError(ev["code"])
                except TimeoutError:  # no final in time: use what was heard so far, if anything
                    text = last.strip()
        except sarvam_ws.StreamError as e:
            log.warning("stt failed: %s", e.code)
            await self.error(e.code)
            return None
        finally:
            self.stt = self.deadline = None
        return text, lang_hint

    async def speak(self, text: str, language: str) -> None:
        """Stream the reply as PCM; if streaming TTS is unavailable or fails at the start, use the REST provider."""
        started = False
        if config.tts_provider() == "sarvam":
            try:
                async with aclosing(sarvam_ws.tts_stream(text, language)) as chunks:
                    async for pcm in chunks:
                        if not started:
                            await self.send({"type": "audio_start", "sample_rate": sarvam_ws.TTS_RATE})
                            started = True
                        await self.send({"type": "audio", "pcm": base64.b64encode(pcm).decode()})
            except sarvam_ws.StreamError as e:
                log.warning("tts stream failed: %s", e.code)
            if started:  # also after a mid-stream failure: no second voice on top of what was already played
                return await self.send({"type": "audio_end"})
        url = await run_in_threadpool(get_tts().synthesize, text, language)
        if url:
            await self.send({"type": "reply_audio", "data_url": url})
        else:  # demo mode or TTS down: tell the browser to speak reply_text itself right away
            await self.send({"type": "no_audio"})


async def serve(ws: WebSocket, session_id: str) -> None:
    await ws.accept()
    if not (config.settings.STREAMING_ENABLED and config.stt_provider() == "sarvam"):
        await ws.send_json({"type": "error", "error_code": "STREAMING_UNAVAILABLE"})
        return await ws.close()
    voice = Voice(ws, session_id)
    try:
        while True:
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect":
                break
            if msg.get("bytes") is not None:
                await voice.audio(msg["bytes"])
            elif msg.get("text") is not None:
                await voice.command(msg["text"])
    finally:
        await voice.cancel()

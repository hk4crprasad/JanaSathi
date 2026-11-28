"""Sarvam realtime WebSocket clients: streaming STT (saaras:v4) and streaming TTS (bulbul:v3).

Verified against the live API (Nov 2026):
- STT language codes here are od -> "or-IN" (REST STT and TTS use "od-IN"); "auto" detects the language.
- STT server messages carry the name in "event" (not "type"). A bad key is NOT a handshake error: the socket opens,
  an `error` event with status_code 401 arrives, then the server closes with 1003.
- After `end` the server sends session.end but leaves the socket open, so the iterator stops there.
- TTS linear16 chunks are raw PCM16LE at 24 kHz with no WAV header.
Never log transcripts or reply text here.
"""
import asyncio
import base64
import json
from contextlib import asynccontextmanager
from urllib.parse import urlencode

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidStatus, WebSocketException

from app import config

STT_URL = "wss://api.sarvam.ai/speech-to-text-realtime/ws"
TTS_URL = "wss://api.sarvam.ai/text-to-speech/ws?model=bulbul:v3&send_completion_event=true"
STT_LANG = {"or": "or-IN", "hi": "hi-IN", "en": "en-IN"}
TTS_LANG = {"or": "od-IN", "hi": "hi-IN", "en": "en-IN"}
TTS_RATE = 24000
MAX_FRAME = 16000  # Sarvam accepts at most 500 ms (16000 bytes) per audio_input


class StreamError(Exception):
    """code is the error_code sent to the browser: STT_AUTH | STT_BUSY | STT_ERROR (TTS failures use TTS_ERROR)."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _code(status: int | None) -> str:
    """HTTP-style status or WebSocket close code -> our error code."""
    if status in (401, 403, 1003):
        return "STT_AUTH"
    if status in (429, 503, 1011):
        return "STT_BUSY"
    return "STT_ERROR"


def _headers() -> dict:
    return {"api-subscription-key": config.settings.SARVAM_API_KEY}


class STTSession:
    def __init__(self, ws):
        self._ws = ws

    async def _send(self, msg: dict) -> None:
        try:
            await self._ws.send(json.dumps(msg))
        except ConnectionClosed:
            pass  # the event iterator reports why the socket is gone

    async def send_pcm(self, pcm: bytes) -> None:
        """PCM16LE 16 kHz mono; split into frames Sarvam accepts."""
        for i in range(0, len(pcm), MAX_FRAME):
            await self._send({"event": "audio_input", "audio": base64.b64encode(pcm[i:i + MAX_FRAME]).decode()})

    async def end(self) -> None:
        await self._send({"event": "end"})

    async def __aiter__(self):
        """Normalized events: ready, speech_start, speech_end, partial{text}, final{text, language}, end, error{code}.
        `ready` (session.begin) means the key and parameters were accepted. Stops after `end` or `error`."""
        try:
            async for raw in self._ws:
                d = json.loads(raw)
                kind = d.get("event")
                if kind == "session.begin":
                    yield {"type": "ready"}
                elif kind == "vad.speech_start":
                    yield {"type": "speech_start"}
                elif kind == "vad.speech_end":
                    yield {"type": "speech_end"}
                elif kind == "transcript.partial":
                    yield {"type": "partial", "text": d.get("text") or ""}
                elif kind == "transcript.final":
                    yield {"type": "final", "text": d.get("text") or "", "language": d.get("language")}
                elif kind == "session.end":
                    yield {"type": "end"}
                    return
                elif kind == "error":
                    yield {"type": "error", "code": _code(d.get("status_code"))}
                    return
        except ConnectionClosed as e:
            yield {"type": "error", "code": _code(e.rcvd.code if e.rcvd else None)}
        except ValueError:
            yield {"type": "error", "code": "STT_ERROR"}


@asynccontextmanager
async def stt_session(lang: str | None, keyterms: list[str]):
    """Open a realtime STT socket. lang = "or" | "hi" | "en" | None (auto-detect). Raises StreamError."""
    query = urlencode({
        "model": "saaras:v4",
        "language_code": STT_LANG.get(lang or "", "auto"),
        "mode": "codemix",
        "stream_type": "fast",
        "endpointing": "vad",
        "encoding": "linear16",
        "sample_rate": 16000,
        "keyterms": json.dumps(keyterms[:50], ensure_ascii=False),
    })
    for attempt in (1, 2):
        try:
            ws = await connect(f"{STT_URL}?{query}", additional_headers=_headers(), open_timeout=10,
                               ping_interval=None, close_timeout=2)
            break
        except InvalidStatus as e:
            code = _code(e.response.status_code)
        except (OSError, TimeoutError, WebSocketException):
            code = "STT_ERROR"
        if code != "STT_BUSY" or attempt == 2:
            raise StreamError(code)
        await asyncio.sleep(1)  # busy: one retry
    try:
        yield STTSession(ws)
    finally:
        await ws.close()


async def tts_stream(text: str, lang: str):
    """Yield raw PCM16LE (24 kHz mono) chunks for `text`. lang = "or" | "hi" | "en". 15 s overall.
    Raises StreamError("TTS_ERROR") on any failure. Callers should wrap this in contextlib.aclosing."""
    config_msg = {"type": "config", "data": {
        "language_code": TTS_LANG.get(lang, "en-IN"), "speaker": config.settings.TTS_SPEAKER, "pace": 0.95,
        "output_audio_codec": "linear16", "speech_sample_rate": TTS_RATE, "min_buffer_size": 30,
        "max_chunk_length": 150,
    }}
    try:
        async with asyncio.timeout(15):
            async with connect(TTS_URL, additional_headers=_headers(), open_timeout=10, ping_interval=None,
                               close_timeout=2) as ws:
                await ws.send(json.dumps(config_msg))
                await ws.send(json.dumps({"type": "text", "data": {"text": text[:2500]}}))
                await ws.send(json.dumps({"type": "flush"}))
                async for raw in ws:
                    msg = json.loads(raw)
                    data = msg.get("data") or {}
                    if msg.get("type") == "audio":
                        yield base64.b64decode(data["audio"])
                    elif msg.get("type") == "event" and data.get("event_type") == "final":
                        return
                    elif msg.get("type") == "error":
                        raise StreamError("TTS_ERROR")
                raise StreamError("TTS_ERROR")  # closed before the final event
    except (OSError, TimeoutError, WebSocketException, ValueError, KeyError, TypeError) as e:
        raise StreamError("TTS_ERROR") from e

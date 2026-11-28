"""/ws/voice with fake Sarvam sockets: no network."""
import asyncio
from contextlib import asynccontextmanager

import pytest
from starlette.websockets import WebSocketDisconnect

from app import config
from app.stream import sarvam_ws, voice

FRAME = b"\x01\x00" * 1600  # 100 ms of PCM16 16 kHz


class FakeSTT:
    """Plays its events once it has seen `after` audio frames, or on end() (the user's stop)."""

    def __init__(self, events, after=2):
        self.events, self.after, self.frames, self.ended = events, after, [], False
        self.ready = asyncio.Event()

    async def send_pcm(self, pcm):
        self.frames.append(pcm)
        if len(self.frames) >= self.after:
            self.ready.set()

    async def end(self):
        self.ended = True
        self.ready.set()

    async def __aiter__(self):
        yield {"type": "ready"}
        await self.ready.wait()
        for ev in self.events:
            yield ev
        await asyncio.sleep(30)  # a real socket stays open until the server closes it


def final(text, language="or-IN"):
    return [{"type": "speech_start"}, {"type": "partial", "text": text}, {"type": "speech_end"},
            {"type": "final", "text": text, "language": language}]


def fake_stt(monkeypatch, *plans, seen=None):
    """Each stt_session() call takes the next plan: a list of events, or an exception to raise."""
    plans, seen = list(plans), seen if seen is not None else {}

    @asynccontextmanager
    async def session(lang, keyterms):
        plan = plans.pop(0)
        if isinstance(plan, Exception):
            raise plan
        seen.update(lang=lang, keyterms=keyterms, stt=FakeSTT(plan, after=seen.get("after", 2)))
        yield seen["stt"]

    monkeypatch.setattr(sarvam_ws, "stt_session", session)
    return seen


def fake_tts(monkeypatch, chunks=(b"\x00\x01" * 100, b"\x02\x03" * 100), fail_after=None):
    async def stream(text, lang):
        for i, c in enumerate(chunks):
            if i == fail_after:
                raise sarvam_ws.StreamError("TTS_ERROR")
            yield c
        if fail_after == len(chunks):
            raise sarvam_ws.StreamError("TTS_ERROR")

    monkeypatch.setattr(sarvam_ws, "tts_stream", stream)


@pytest.fixture()
def live(monkeypatch):
    """A Sarvam key is set, so streaming is available; the LLM stays rule-based and offline."""
    monkeypatch.setattr(config.settings, "SARVAM_API_KEY", "test-key")
    monkeypatch.setattr(config.settings, "LLM_PROVIDER", "rule-based")
    monkeypatch.setattr(config.settings, "RATE_LIMIT_ENABLED", True)


def new_session(client):
    return client.post("/api/session").json()["session_id"]


def until(ws, last):
    """Receive JSON messages up to and including the first one of type `last`."""
    out = []
    while not out or out[-1]["type"] != last:
        out.append(ws.receive_json())
    return out


def speak(ws):
    ws.send_json({"type": "start"})
    assert ws.receive_json() == {"type": "listening"}
    ws.send_bytes(FRAME)
    ws.send_bytes(FRAME)


def test_full_turn_streams_reply_audio(client, live, monkeypatch):
    seen = fake_stt(monkeypatch, final("Odia"))
    fake_tts(monkeypatch)
    sid = new_session(client)
    with client.websocket_connect(f"/ws/voice?session_id={sid}") as ws:
        speak(ws)
        msgs = until(ws, "audio_end")
    assert [m["type"] for m in msgs] == ["speech_start", "partial", "final", "turn", "audio_start", "audio", "audio",
                                         "audio_end"]
    assert msgs[1]["text"] == "Odia" and msgs[2] == {"type": "final", "text": "Odia"}
    turn = msgs[3]
    assert turn["state"] == "ISSUE" and turn["language"] == "or" and turn["reply_audio"] is None
    assert turn["transcript"] == "Odia" and turn["reply_text"] and turn["error_code"] is None
    assert msgs[4]["sample_rate"] == 24000 and msgs[5]["pcm"]
    assert seen["lang"] is None and len(seen["keyterms"]) <= 50 and len(seen["stt"].frames) == 2
    assert client.get(f"/api/session/{sid}").json()["state"] == "ISSUE"  # persisted like POST /api/turn


def test_session_language_and_district_keyterms_are_passed_to_stt(client, live, monkeypatch):
    sid = new_session(client)
    client.post("/api/turn", data={"session_id": sid, "text": "Hindi"})
    seen = fake_stt(monkeypatch, final("pani nahi aa raha", "hi-IN"))
    fake_tts(monkeypatch)
    with client.websocket_connect(f"/ws/voice?session_id={sid}") as ws:
        speak(ws)
        until(ws, "audio_end")
    assert seen["lang"] == "hi"


def test_stop_asks_sarvam_to_finalize(client, live, monkeypatch):
    seen = fake_stt(monkeypatch, final("Odia"))
    seen["after"] = 99  # only end() releases the events
    fake_tts(monkeypatch)
    sid = new_session(client)
    with client.websocket_connect(f"/ws/voice?session_id={sid}") as ws:
        ws.send_json({"type": "start"})
        assert ws.receive_json()["type"] == "listening"
        ws.send_bytes(FRAME)
        ws.send_json({"type": "stop"})
        msgs = until(ws, "audio_end")
    assert seen["stt"].ended and [m["type"] for m in msgs][:4] == ["speech_start", "partial", "final", "turn"]


def test_empty_final_is_a_no_speech_turn(client, live, monkeypatch):
    fake_stt(monkeypatch, [{"type": "speech_start"}, {"type": "final", "text": "  ", "language": None}, {"type": "end"}])
    fake_tts(monkeypatch)
    sid = new_session(client)
    with client.websocket_connect(f"/ws/voice?session_id={sid}") as ws:
        speak(ws)
        msgs = until(ws, "audio_end")
    types = [m["type"] for m in msgs]
    assert types[:3] == ["speech_start", "final", "turn"] and msgs[1]["text"] == ""
    assert msgs[2]["error_code"] == "NO_SPEECH" and msgs[2]["state"] == "WELCOME"


def test_stt_error_keeps_socket_and_session_usable(client, live, monkeypatch):
    fake_stt(monkeypatch, sarvam_ws.StreamError("STT_AUTH"), [{"type": "error", "code": "STT_BUSY"}], final("Odia"))
    fake_tts(monkeypatch)
    sid = new_session(client)
    with client.websocket_connect(f"/ws/voice?session_id={sid}") as ws:
        ws.send_json({"type": "start"})
        assert ws.receive_json() == {"type": "error", "error_code": "STT_AUTH"}
        ws.send_json({"type": "ping"})
        assert ws.receive_json() == {"type": "pong"}
        assert client.get(f"/api/session/{sid}").json()["state"] == "WELCOME"
        ws.send_json({"type": "start"})  # an error event from an open socket is reported the same way
        assert ws.receive_json()["type"] == "listening"
        ws.send_bytes(FRAME)
        ws.send_bytes(FRAME)
        assert ws.receive_json() == {"type": "error", "error_code": "STT_BUSY"}
        speak(ws)  # the third try works
        assert until(ws, "audio_end")[-1]["type"] == "audio_end"
    assert client.get(f"/api/session/{sid}").json()["state"] == "ISSUE"


def test_unknown_session(client, live, monkeypatch):
    fake_stt(monkeypatch)
    with client.websocket_connect("/ws/voice?session_id=nope") as ws:
        ws.send_json({"type": "start"})
        assert ws.receive_json() == {"type": "error", "error_code": "SESSION_NOT_FOUND"}


@pytest.mark.parametrize("key,flag", [("", True), ("test-key", False)])
def test_streaming_unavailable(client, monkeypatch, key, flag):
    monkeypatch.setattr(config.settings, "SARVAM_API_KEY", key)
    monkeypatch.setattr(config.settings, "STREAMING_ENABLED", flag)
    with client.websocket_connect("/ws/voice?session_id=x") as ws:
        assert ws.receive_json() == {"type": "error", "error_code": "STREAMING_UNAVAILABLE"}
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()


def test_tts_stream_failure_falls_back_to_rest_tts(client, live, monkeypatch):
    fake_stt(monkeypatch, final("Odia"))
    fake_tts(monkeypatch, fail_after=0)

    class RestTTS:
        def synthesize(self, text, language):
            return "data:audio/mpeg;base64,AAAA"

    monkeypatch.setattr(voice, "get_tts", lambda: RestTTS())
    sid = new_session(client)
    with client.websocket_connect(f"/ws/voice?session_id={sid}") as ws:
        speak(ws)
        msgs = until(ws, "reply_audio")
    assert [m["type"] for m in msgs][-2:] == ["turn", "reply_audio"]
    assert msgs[-1]["data_url"] == "data:audio/mpeg;base64,AAAA"


def test_tts_failure_after_audio_started_just_ends_the_audio(client, live, monkeypatch):
    fake_stt(monkeypatch, final("Odia"))
    fake_tts(monkeypatch, fail_after=1)
    sid = new_session(client)
    with client.websocket_connect(f"/ws/voice?session_id={sid}") as ws:
        speak(ws)
        msgs = until(ws, "audio_end")
    assert [m["type"] for m in msgs][-4:] == ["turn", "audio_start", "audio", "audio_end"]


def test_start_rate_cap(client, live, monkeypatch):
    monkeypatch.setattr(voice, "MAX_STARTS_PER_MINUTE", 2)
    fake_stt(monkeypatch, *[[] for _ in range(2)])
    sid = new_session(client)
    with client.websocket_connect(f"/ws/voice?session_id={sid}") as ws:
        for _ in range(2):
            ws.send_json({"type": "start"})
            assert ws.receive_json()["type"] == "listening"
        ws.send_json({"type": "start"})
        assert ws.receive_json() == {"type": "error", "error_code": "RATE_LIMITED"}


def test_no_tts_at_all_tells_browser_to_speak_itself(client, live, monkeypatch):
    fake_stt(monkeypatch, final("Odia"))
    fake_tts(monkeypatch, fail_after=0)

    class NoTTS:
        def synthesize(self, text, language):
            return None

    monkeypatch.setattr(voice, "get_tts", lambda: NoTTS())
    sid = new_session(client)
    with client.websocket_connect(f"/ws/voice?session_id={sid}") as ws:
        speak(ws)
        msgs = until(ws, "no_audio")
    assert [m["type"] for m in msgs][-2:] == ["turn", "no_audio"]

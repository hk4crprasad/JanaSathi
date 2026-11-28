import re

from app.stt.base import STTError


def new_session(client):
    return client.post("/api/session").json()["session_id"]


def turn(client, sid, **data):
    files = data.pop("files", None)
    r = client.post("/api/turn", data={"session_id": sid, **data}, files=files)
    assert r.status_code == 200, r.text
    return r.json()


def test_sample_script_reaches_final_through_the_api(client):
    sid = new_session(client)
    out = turn(client, sid, text="")
    assert out["state"] == "LANGUAGE" and "Odia, Hindi or English" in out["reply_text"]
    for _ in range(8):
        out = turn(client, sid, sample="or")
        assert out["reply_audio"] is None  # demo mode: the browser speaks it
        if out["state"] == "FINAL":
            break
    assert out["state"] == "FINAL" and out["step"] == 4 and out["error_code"] is None
    assert out["complaint"]["id"] and "Kendupali" in out["complaint"]["text_en"]
    assert re.search("[଀-୿]", out["complaint"]["text_or"])

    restored = client.get(f"/api/session/{sid}").json()  # reload at FINAL shows the complaint cards
    assert restored["state"] == "FINAL" and restored["complaint"] == out["complaint"]
    assert restored["slots"]["village"]["value"] == "Kendupali"


def test_hinglish_sample_and_session_restore_mid_flow(client):
    sid = new_session(client)
    turn(client, sid, sample="hinglish")
    out = turn(client, sid, sample="hinglish")
    assert out["state"] == "DETAILS" and out["language"] == "hi"
    restored = client.get(f"/api/session/{sid}").json()
    assert restored["state"] == "DETAILS" and restored["language"] == "hi"
    assert restored["reply_text"] in out["reply_text"] and restored["show_typing"] is False
    assert restored["slots"]["category"]["value"] == "electricity" and "complaint" not in restored


def test_audio_upload_in_demo_mode_uses_mock_stt(client):
    sid = new_session(client)
    out = turn(client, sid, files={"audio": ("speech.mp4", b"fake", "audio/mp4")})
    assert out["transcript"] == "ଓଡ଼ିଆ" and out["state"] == "ISSUE" and out["language"] == "or"


def test_empty_audio_transcript_counts_as_silence(client, monkeypatch):
    from app import main
    from app.stt.base import STTResult

    class Quiet:
        def transcribe(self, *a, **k):
            return STTResult(transcript="  ")

    monkeypatch.setattr(main, "get_stt", lambda: Quiet())
    out = turn(client, new_session(client), files={"audio": ("s.webm", b"x", "audio/webm")})
    assert out["error_code"] == "NO_SPEECH" and out["state"] == "WELCOME"


def test_stt_failure_keeps_session_and_offers_typing(client, monkeypatch):
    from app import main

    class Down:
        def __init__(self, code):
            self.code = code

        def transcribe(self, *a, **k):
            raise STTError(self.code)

    sid = new_session(client)
    turn(client, sid, sample="or")
    for code, busy in [("STT_AUTH", False), ("STT_BAD_AUDIO", False), ("STT_BUSY", True)]:
        monkeypatch.setattr(main, "get_stt", lambda code=code: Down(code))
        out = turn(client, sid, files={"audio": ("s.webm", b"x", "audio/webm")})
        assert out["error_code"] == code and out["show_typing"] is True and out["state"] == "ISSUE"
        assert ("busy" in out["reply_text"].lower() or "ବ୍ୟସ୍ତ" in out["reply_text"]) == busy
    assert client.get(f"/api/session/{sid}").json()["state"] == "ISSUE"


def test_unknown_session_and_typed_text(client):
    assert client.post("/api/turn", data={"session_id": "nope", "text": "hi"}).status_code == 404
    sid = new_session(client)
    out = turn(client, sid, text="Hindi")
    assert out["language"] == "hi" and out["state"] == "ISSUE" and out["transcript"] == "Hindi"

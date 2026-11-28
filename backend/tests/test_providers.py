"""Sarvam STT / TTS / LLM through httpx.MockTransport: no network."""
import json

import httpx
import pytest

from app import config
from app.flow import engine, samples
from app.llm import client as llm
from app.stt import FallbackSTT, get_stt
from app.stt.base import STTError
from app.stt.mock import MockSTT
from app.stt.sarvam import SarvamSTT
from app.tts import get_tts
from app.tts.mock import MockTTS
from app.tts.sarvam import SarvamTTS


@pytest.fixture()
def sarvam(monkeypatch):
    """Pretend a Sarvam key exists and route every httpx.Client through a handler the test provides."""
    monkeypatch.setattr(config.settings, "SARVAM_API_KEY", "test-key")
    monkeypatch.setattr("app.http.time.sleep", lambda s: None)
    calls: list[httpx.Request] = []
    real_client = httpx.Client

    def route(handler):
        def wrapped(request):
            calls.append(request)
            return handler(request)

        monkeypatch.setattr(httpx, "Client", lambda **kw: real_client(transport=httpx.MockTransport(wrapped), **kw))
        return calls

    return route


def stt_call(**kw):
    args = dict(audio=b"RIFF", filename="speech.mp4", content_type="audio/mp4", language="or", keyterms=["Attabira"])
    return SarvamSTT().transcribe(**{**args, **kw})


# ------------------------------------------------------------------------ STT


def test_stt_request_fields_and_response(sarvam):
    calls = sarvam(lambda r: httpx.Response(200, json={"transcript": "ପାଣି ନାହିଁ", "language_code": "od-IN", "language_probability": None}))
    res = stt_call(keyterms=["Attabira", "Bargarh"])
    assert (res.transcript, res.language_code, res.language_probability) == ("ପାଣି ନାହିଁ", "od-IN", None)
    req = calls[0]
    assert str(req.url) == "https://api.sarvam.ai/speech-to-text"
    assert req.headers["api-subscription-key"] == "test-key"
    body = req.content.decode("latin-1")
    for field, value in [("model", "saaras:v4"), ("mode", "codemix"), ("language_code", "od-IN"),
                         ("keyterms", '["Attabira", "Bargarh"]')]:
        assert f'name="{field}"\r\n\r\n{value}\r\n' in body
    # the upload's own filename and type go through unchanged (iOS records mp4)
    assert 'name="file"; filename="speech.mp4"' in body and "Content-Type: audio/mp4" in body


def test_stt_language_maps_and_unknown(sarvam):
    calls = sarvam(lambda r: httpx.Response(200, json={"transcript": "x"}))
    for lang, code in [("hi", "hi-IN"), ("en", "en-IN"), (None, "unknown")]:
        stt_call(language=lang)
        assert f'name="language_code"\r\n\r\n{code}\r\n' in calls[-1].content.decode("latin-1")


def test_stt_codec_suffix_is_dropped_from_content_type(sarvam):
    calls = sarvam(lambda r: httpx.Response(200, json={"transcript": "x"}))
    stt_call(filename="speech.webm", content_type="audio/webm;codecs=opus")
    assert "Content-Type: audio/webm\r\n" in calls[0].content.decode("latin-1")


@pytest.mark.parametrize("status,code", [(400, "STT_BAD_AUDIO"), (403, "STT_AUTH"), (500, "STT_ERROR")])
def test_stt_error_mapping(sarvam, status, code):
    sarvam(lambda r: httpx.Response(status, json={"error": "x"}))
    with pytest.raises(STTError) as e:
        stt_call()
    assert e.value.code == code


def test_stt_busy_retries_once_then_gives_up(sarvam):
    calls = sarvam(lambda r: httpx.Response(429))
    with pytest.raises(STTError) as e:
        stt_call()
    assert e.value.code == "STT_BUSY" and len(calls) == 2


def test_stt_busy_then_ok(sarvam):
    answers = iter([httpx.Response(503), httpx.Response(200, json={"transcript": "ok"})])
    sarvam(lambda r: next(answers))
    assert stt_call().transcript == "ok"


def test_stt_timeout_is_stt_error(sarvam):
    def boom(request):
        raise httpx.ReadTimeout("slow")

    sarvam(boom)
    with pytest.raises(STTError) as e:
        stt_call()
    assert e.value.code == "STT_ERROR"


def test_get_stt_without_keys_is_mock():
    stt = get_stt()
    assert isinstance(stt.providers[0], MockSTT) and len(stt.providers) == 1
    res = stt.transcribe(b"x", "a.webm", "audio/webm", "hi", [], state="ISSUE")
    assert res.transcript == samples.sample_line("hinglish", "ISSUE") and res.language_code == "hi-IN"


def test_get_stt_priority_and_fallthrough(sarvam, monkeypatch):
    monkeypatch.setattr(config.settings, "WISPR_API_KEY", "w")
    stt = get_stt()
    assert [type(p).__name__ for p in stt.providers] == ["WisprSTT", "SarvamSTT"]
    sarvam(lambda r: httpx.Response(200, json={"transcript": "from sarvam"}))
    # the Wispr stub says NOT_CONFIGURED, so Sarvam answers
    assert stt.transcribe(b"x", "a.webm", "audio/webm", "or", []).transcript == "from sarvam"


def test_auth_error_is_not_swallowed_and_mock_never_replaces_a_real_provider(sarvam):
    sarvam(lambda r: httpx.Response(403))
    stt = get_stt()
    assert [type(p).__name__ for p in stt.providers] == ["SarvamSTT"]
    with pytest.raises(STTError) as e:
        stt.transcribe(b"x", "a.webm", "audio/webm", "or", [])
    assert e.value.code == "STT_AUTH"


def test_fallthrough_stops_at_auth_error():
    class Fails:
        def __init__(self, code):
            self.code = code

        def transcribe(self, *a, **k):
            raise STTError(self.code)

    class Works:
        def transcribe(self, *a, **k):
            return "worked"

    assert FallbackSTT([Fails("STT_BUSY"), Works()]).transcribe() == "worked"
    with pytest.raises(STTError) as e:
        FallbackSTT([Fails("STT_BAD_AUDIO"), Works()]).transcribe()
    assert e.value.code == "STT_BAD_AUDIO"


# ------------------------------------------------------------------------ TTS


def test_tts_returns_data_url_and_sends_documented_fields(sarvam):
    calls = sarvam(lambda r: httpx.Response(200, json={"audios": ["QUJD"]}))
    assert SarvamTTS().synthesize("x" * 3000, "or") == "data:audio/mpeg;base64,QUJD"
    req = calls[0]
    assert str(req.url) == "https://api.sarvam.ai/text-to-speech" and req.headers["api-subscription-key"] == "test-key"
    body = json.loads(req.content)
    assert len(body.pop("text")) == 2500
    assert body == {"language_code": "od-IN", "model": "bulbul:v3", "speaker": "priya",
                    "output_audio_codec": "mp3", "pace": 0.9}


@pytest.mark.parametrize("handler", [
    lambda r: httpx.Response(500),
    lambda r: httpx.Response(200, json={"audios": []}),
    lambda r: httpx.Response(200, text="not json"),
    lambda r: (_ for _ in ()).throw(httpx.ConnectError("down")),
])
def test_tts_errors_return_none(sarvam, handler):
    sarvam(handler)
    assert SarvamTTS().synthesize("hello", "en") is None


def test_get_tts_follows_key(monkeypatch):
    assert isinstance(get_tts(), MockTTS) and get_tts().synthesize("x", "en") is None
    monkeypatch.setattr(config.settings, "SARVAM_API_KEY", "k")
    assert isinstance(get_tts(), SarvamTTS)


# ------------------------------------------------------------------------ LLM


def chat_ok(content):
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


def ask(**kw):
    args = dict(state="DETAILS", slots={}, language="or", asking_slot="village", transcript="Kendupali")
    return llm.extract(**{**args, **kw})


GOOD = {"intent": "provide_info", "category": None, "slots": {"village": {"value": "Kendupali", "confidence": 0.9}},
        "language_detected": "or", "reply_text": "", "next_state": None, "needs_confirmation": [], "alternatives": {}}


def test_llm_request_shape(sarvam):
    calls = sarvam(lambda r: chat_ok(json.dumps(GOOD)))
    ext = ask(slots={"duration": "5 days"})
    assert ext.slots["village"].value == "Kendupali" and ext.slots["village"].confidence == 0.9
    req = calls[0]
    assert str(req.url) == "https://api.sarvam.ai/v1/chat/completions"
    assert req.headers["api-subscription-key"] == "test-key" and req.headers["authorization"] == "Bearer test-key"
    body = json.loads(req.content)
    assert body["model"] == "sarvam-105b" and body["max_tokens"] == 800 and body["temperature"] == 0.2
    assert body["response_format"] == {"type": "json_object"}
    assert "reasoning_effort" in body and body["reasoning_effort"] is None
    assert [m["role"] for m in body["messages"]] == ["system", "user"] and body["messages"][1]["content"] == "Kendupali"
    assert "5 days" in body["messages"][0]["content"] and "Bargarh" in body["messages"][0]["content"]


def test_llm_generic_provider_gets_bearer_only(monkeypatch, sarvam):
    monkeypatch.setattr(config.settings, "SARVAM_API_KEY", "")
    monkeypatch.setattr(config.settings, "LLM_API_KEY", "other-key")
    calls = sarvam(lambda r: chat_ok(json.dumps(GOOD)))
    ask()
    assert "api-subscription-key" not in calls[0].headers and calls[0].headers["authorization"] == "Bearer other-key"
    assert "reasoning_effort" not in json.loads(calls[0].content)


def test_llm_fenced_json_is_parsed(sarvam):
    sarvam(lambda r: chat_ok("```json\n" + json.dumps(GOOD) + "\n```"))
    assert ask().slots["village"].value == "Kendupali"


def test_llm_tolerates_bare_string_slots(sarvam):
    sarvam(lambda r: chat_ok('{"intent": "provide_info", "slots": {"village": "Kendupali", "duration": {"value": 5, "confidence": "0.9"}}}'))
    ext = ask()
    assert ext.slots["village"].value == "Kendupali" and ext.slots["duration"].value == "5"


def test_llm_invalid_json_twice_raises(sarvam):
    calls = sarvam(lambda r: chat_ok("sorry, I cannot do that"))
    with pytest.raises(llm.LLMInvalid):
        ask()
    assert len(calls) == 2


def test_llm_invalid_then_valid_retries_once(sarvam):
    answers = iter([chat_ok("{broken"), chat_ok(json.dumps(GOOD))])
    sarvam(lambda r: next(answers))
    assert ask().slots["village"].value == "Kendupali"


def test_llm_schema_violation_counts_as_invalid(sarvam):
    sarvam(lambda r: chat_ok('{"slots": {"village": {"confidence": 0.9}}}'))  # no value
    with pytest.raises(llm.LLMInvalid):
        ask()


def test_llm_busy_twice_is_unavailable(sarvam):
    calls = sarvam(lambda r: httpx.Response(503))
    with pytest.raises(llm.LLMUnavailable):
        ask()
    assert len(calls) == 2


def test_llm_busy_then_ok_and_http_error(sarvam):
    answers = iter([httpx.Response(429), chat_ok(json.dumps(GOOD))])
    sarvam(lambda r: next(answers))
    assert ask().intent == "provide_info"
    sarvam(lambda r: httpx.Response(401))
    with pytest.raises(llm.LLMUnavailable):
        ask()


# ------------------------------------------------- engine with an LLM configured


def test_engine_snaps_llm_places_and_confirms_near_misses(convo, sarvam):
    # LLM mode is "on" (key set); its answers come from this canned reply.
    answers = iter([
        {"intent": "provide_info", "category": "water", "slots": {"duration": {"value": "5 days", "confidence": 0.95}},
         "language_detected": "or"},
        {"slots": {"village": {"value": "Kendupali", "confidence": 0.9}}},
        {"slots": {"block": {"value": "Atabira", "confidence": 0.95}}},
    ])
    sarvam(lambda r: chat_ok(json.dumps(next(answers))))
    out = convo.say("ଆମ ଗାଁରେ ପାଞ୍ଚ ଦିନ ହେଲା ପାଣି ଆସୁନି")
    assert out["state"] == "DETAILS" and out["language"] == "or" and out["slots"]["duration"]["confirmed"]
    convo.say("ଆମ ଗାଁର ନାଁ କେନ୍ଦୁପାଲି")
    out = convo.say("ଅଟବିରା")
    assert out["slots"]["block"]["value"] == "Attabira" and out["needs_confirmation"] == ["block"]


def test_engine_falls_back_to_rules_when_llm_is_down(convo, sarvam):
    sarvam(lambda r: httpx.Response(503))
    out = convo.say("Hamare gaon mein teen din se bijli nahi hai")
    assert out["state"] == "DETAILS" and out["slots"]["category"]["value"] == "electricity" and out["error_code"] is None


def test_engine_llm_invalid_and_nothing_extracted(convo, sarvam):
    sarvam(lambda r: chat_ok("nonsense"))
    convo.say("English")
    out = convo.say("hmm hmm")
    assert out["error_code"] == "LLM_INVALID" and out["state"] == "ISSUE"
    assert "did not understand" in out["reply_text"]
    out = convo.say("water is gone")  # rules rescue it even though the LLM keeps failing
    assert out["state"] == "DETAILS" and out["error_code"] is None


def test_engine_honours_llm_intent_the_keywords_missed(convo, sarvam):
    convo.say("English")
    convo.say("no water")
    convo.say("Kendupali")
    convo.say("Atabira")  # no key yet: rules path, creates a pending confirm
    answers = iter([{"intent": "yes"}])
    sarvam(lambda r: chat_ok(json.dumps(next(answers))))
    out = convo.say("bilkul")  # not in the keyword list
    assert out["slots"]["block"]["confirmed"] is True and out["state"] == "DETAILS"

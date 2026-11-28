from app.flow import samples
from app.stt.base import STTProvider, STTResult


class MockSTT(STTProvider):
    """Demo mode: ignores the audio and returns the next canned line of the scripted demo."""

    def transcribe(self, audio, filename, content_type, language, keyterms, *, state="WELCOME", asking_slot=None):
        script = "hinglish" if language == "hi" else "or"
        code = "hi-IN" if script == "hinglish" else "od-IN"
        return STTResult(transcript=samples.sample_line(script, state, asking_slot), language_code=code)

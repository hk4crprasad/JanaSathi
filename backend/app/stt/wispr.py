from app.stt.base import STTError, STTProvider


class WisprSTT(STTProvider):
    # Stub: Wispr dev access is not approved. Raising NOT_CONFIGURED makes the fallback try Sarvam next.
    def transcribe(self, audio, filename, content_type, language, keyterms, *, state="WELCOME", asking_slot=None):
        raise STTError("STT_NOT_CONFIGURED", "Wispr not configured")

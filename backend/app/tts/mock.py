from app.tts.base import TTSProvider


class MockTTS(TTSProvider):
    def synthesize(self, text: str, language: str) -> str | None:
        return None  # frontend falls back to speechSynthesis

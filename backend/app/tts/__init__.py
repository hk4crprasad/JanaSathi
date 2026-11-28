from app import config
from app.tts.base import TTSProvider
from app.tts.mock import MockTTS
from app.tts.sarvam import SarvamTTS


def get_tts() -> TTSProvider:
    return SarvamTTS() if config.tts_provider() == "sarvam" else MockTTS()

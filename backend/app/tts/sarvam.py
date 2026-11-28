import httpx

from app import config, http
from app.tts.base import TTSProvider

URL = "https://api.sarvam.ai/text-to-speech"
LANG_CODE = {"or": "od-IN", "hi": "hi-IN", "en": "en-IN"}


class SarvamTTS(TTSProvider):
    def synthesize(self, text: str, language: str) -> str | None:
        body = {
            "text": text[:2500],
            "language_code": LANG_CODE.get(language, "en-IN"),
            "model": "bulbul:v3",
            "speaker": config.settings.TTS_SPEAKER,
            "output_audio_codec": "mp3",
            "pace": 0.9,  # a little slower for elderly listeners
        }
        try:
            resp = http.post(URL, timeout=20, json=body,
                             headers={"api-subscription-key": config.settings.SARVAM_API_KEY})
            audio = resp.json()["audios"][0] if resp.status_code == 200 else None
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
            return None  # the frontend speaks the text with speechSynthesis instead
        return "data:audio/mpeg;base64," + audio if audio else None

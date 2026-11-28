import json

import httpx

from app import config, http
from app.stt.base import STTError, STTProvider, STTResult

URL = "https://api.sarvam.ai/speech-to-text"
LANG_CODE = {"or": "od-IN", "hi": "hi-IN", "en": "en-IN"}


class SarvamSTT(STTProvider):
    def transcribe(self, audio, filename, content_type, language, keyterms, *, state="WELCOME", asking_slot=None):
        # Filename and type come from the browser upload (webm on Android, mp4 on iOS); only the codecs
        # suffix of "audio/webm;codecs=opus" is dropped.
        files = {"file": (filename or "speech.webm", audio, (content_type or "audio/webm").split(";")[0])}
        data = {
            "model": "saaras:v4",
            "mode": "codemix",
            "language_code": LANG_CODE.get(language, "unknown"),
            "keyterms": json.dumps(keyterms[:50], ensure_ascii=False),
        }
        try:
            resp = http.post(URL, timeout=30, headers={"api-subscription-key": config.settings.SARVAM_API_KEY},
                             files=files, data=data)
        except httpx.HTTPError as e:
            raise STTError("STT_ERROR", type(e).__name__) from e
        code = resp.status_code
        if code == 400:
            raise STTError("STT_BAD_AUDIO")
        if code == 403:
            raise STTError("STT_AUTH")
        if code in (429, 503):  # http.post already retried once
            raise STTError("STT_BUSY")
        if code != 200:
            raise STTError("STT_ERROR", f"HTTP {code}")
        try:
            body = resp.json()
            return STTResult(
                transcript=(body.get("transcript") or "").strip(),
                language_code=body.get("language_code"),
                language_probability=body.get("language_probability"),
            )
        except (ValueError, AttributeError) as e:
            raise STTError("STT_ERROR", "bad response") from e

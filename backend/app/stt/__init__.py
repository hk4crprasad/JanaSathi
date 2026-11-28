from app import config
from app.stt.base import STTError, STTProvider, STTResult
from app.stt.mock import MockSTT
from app.stt.sarvam import SarvamSTT
from app.stt.wispr import WisprSTT

# These mean "this provider cannot serve the request": try the next one. Anything else goes to the user.
_FALL_THROUGH = {"STT_NOT_CONFIGURED", "STT_ERROR", "STT_BUSY"}


class FallbackSTT(STTProvider):
    def __init__(self, providers: list[STTProvider]):
        self.providers = providers

    def transcribe(self, *args, **kwargs) -> STTResult:
        error = STTError("STT_ERROR")
        for p in self.providers:
            try:
                return p.transcribe(*args, **kwargs)
            except STTError as e:
                if e.code not in _FALL_THROUGH:
                    raise
                error = e
        raise error


def get_stt() -> STTProvider:
    """wispr (only with WISPR_API_KEY) -> sarvam (only with SARVAM_API_KEY) -> mock when no real provider is set.
    Mock is never a fallback for a real provider's failure: canned text must not replace a user's speech."""
    s = config.settings
    chain: list[STTProvider] = []
    if s.STT_PROVIDER in ("auto", "wispr") and s.WISPR_API_KEY:
        chain.append(WisprSTT())
    if s.STT_PROVIDER in ("auto", "sarvam") and s.SARVAM_API_KEY:
        chain.append(SarvamSTT())
    return FallbackSTT(chain or [MockSTT()])

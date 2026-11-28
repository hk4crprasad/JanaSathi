from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class STTResult:
    transcript: str
    language_code: str | None = None  # BCP-47 as the provider reports it, e.g. "od-IN"
    language_probability: float | None = None


class STTError(Exception):
    """code: STT_NOT_CONFIGURED | STT_ERROR | STT_BUSY (try next provider), STT_AUTH | STT_BAD_AUDIO (tell the user)."""

    def __init__(self, code: str, message: str = ""):
        super().__init__(message or code)
        self.code = code


class STTProvider(ABC):
    @abstractmethod
    def transcribe(
        self,
        audio: bytes,
        filename: str,
        content_type: str,
        language: str | None,  # session language: "or" | "hi" | "en" | None (not chosen yet)
        keyterms: list[str],
        *,
        state: str = "WELCOME",  # only the mock uses these two, to pick the next canned line
        asking_slot: str | None = None,
    ) -> STTResult: ...

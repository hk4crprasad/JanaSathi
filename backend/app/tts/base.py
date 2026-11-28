from abc import ABC, abstractmethod


class TTSProvider(ABC):
    @abstractmethod
    def synthesize(self, text: str, language: str) -> str | None:
        """Return a data URL of the audio, or None to let the browser speak it."""

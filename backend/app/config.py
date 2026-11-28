from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Every field has a safe default: the app must start with no env and no .env file.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "sqlite:////data/janasathi.db"
    SARVAM_API_KEY: str = ""
    WISPR_API_KEY: str = ""
    STT_PROVIDER: str = "auto"
    TTS_PROVIDER: str = "auto"
    LLM_PROVIDER: str = "auto"
    LLM_BASE_URL: str = "https://api.sarvam.ai/v1"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "sarvam-105b"
    TTS_SPEAKER: str = "priya"
    CORS_ORIGINS: str = "*"
    RATE_LIMIT_ENABLED: bool = True
    STREAMING_ENABLED: bool = True  # /ws/voice real-time voice; the browser falls back to REST when off


settings = Settings()


def stt_provider() -> str:
    # Wispr is a stub, so it is never reported as live.
    live = settings.STT_PROVIDER in ("auto", "sarvam") and settings.SARVAM_API_KEY
    return "sarvam" if live else "mock"


def tts_provider() -> str:
    live = settings.TTS_PROVIDER in ("auto", "sarvam") and settings.SARVAM_API_KEY
    return "sarvam" if live else "mock"


def llm_provider() -> str:
    if settings.LLM_PROVIDER in ("mock", "rule-based"):
        return "rule-based"
    if settings.SARVAM_API_KEY:
        return "sarvam"
    if settings.LLM_API_KEY:
        return "openai-compatible"
    return "rule-based"

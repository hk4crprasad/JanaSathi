"""OpenAI-compatible chat client + the Extraction contract the flow engine consumes.

The LLM only EXTRACTS (intent, category, slots). The engine owns state and reply text.
"""
import json

import httpx
from pydantic import BaseModel, ValidationError, field_validator

from app import config, http
from app.flow import places


class LLMError(Exception):
    pass


class LLMUnavailable(LLMError):
    """Network/HTTP failure, or the provider stayed busy after one retry."""


class LLMInvalid(LLMError):
    """Reply was not valid JSON for the contract, even after one retry."""


class SlotValue(BaseModel):
    value: str
    confidence: float = 0.8

    @field_validator("value", mode="before")
    @classmethod
    def _to_str(cls, v):
        return str(v)


class Extraction(BaseModel):
    intent: str = "provide_info"
    category: str | None = None
    slots: dict[str, SlotValue] = {}
    language_detected: str | None = None
    reply_text: str = ""
    next_state: str | None = None
    needs_confirmation: list[str] = []
    alternatives: dict[str, list[str]] = {}

    @field_validator("slots", mode="before")
    @classmethod
    def _bare_strings(cls, v):
        # Tolerate {"village": "Kendupali"} as well as {"village": {"value": ..., "confidence": ...}}.
        if isinstance(v, dict):
            return {k: ({"value": x} if isinstance(x, (str, int, float)) else x) for k, x in v.items()}
        return v


def _system_prompt(state: str, slots: dict, language: str | None, asking_slot: str | None) -> str:
    districts = ", ".join(places.keyterms())
    return f"""You extract structured data for JanaSathi, a voice assistant that helps villagers in Odisha, India file civic complaints.
The user speaks Odia, Hindi, English or a mix; the transcript may be in Odia/Devanagari/Latin script and may contain speech-recognition errors.
Current state: {state}. Chosen language: {language or "not chosen yet"}. Slot being asked now: {asking_slot or "none"}.
Already confirmed slots: {json.dumps(slots, ensure_ascii=False)}.
Odisha districts: {districts}.

Return ONLY one JSON object, no prose, no markdown:
{{"intent": "...", "category": "...", "slots": {{"<slot>": {{"value": "...", "confidence": 0.0}}}}, "language_detected": "or|hi|en|null", "reply_text": "", "next_state": null, "needs_confirmation": [], "alternatives": {{}}}}

Rules:
- intent is one of: provide_info, yes, no, cancel, repeat, change:<slot>, switch_lang:<or|hi|en>.
- category is one of: water, roads, streetlights, electricity, drainage, other (null if the user did not describe a problem).
- Slot names: village, block, district, duration, landmark, people_affected, name, phone. Include a slot only if the user clearly said it in THIS utterance.
- village must be an actual place name; "our village" / "ଆମ ଗାଁ" / "hamara gaon" is not a name, so omit the slot.
- When the user gives a new value for a slot, use intent provide_info with that slot (change:<slot> only when they ask to change it without saying the new value).
- Write village, block and district in English (Latin) spelling. block and district must match official Odisha names.
- duration is normalised as "<n> days", "<n> weeks" or "<n> months".
- confidence below 0.75 means unsure (garbled speech, unclear name). If the user gives two different numbers (e.g. "five or nine days"), put the first in value with confidence 0.5 and both in alternatives, e.g. {{"duration": ["5 days", "9 days"]}}, and name the slot in needs_confirmation.
- reply_text may be empty; the application writes its own replies."""


def _parse(content: str) -> dict:
    # Tolerates ```json fences and any text around the object. Raises ValueError if none.
    return json.loads(content[content.index("{") : content.rindex("}") + 1])


def _chat(messages: list[dict]) -> str:
    s = config.settings
    sarvam = config.llm_provider() == "sarvam"
    key = s.SARVAM_API_KEY if sarvam else s.LLM_API_KEY
    headers = {"Authorization": f"Bearer {key}"}
    body = {
        "model": s.LLM_MODEL,
        "messages": messages,
        "max_tokens": 800,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
    }
    if sarvam:
        headers["api-subscription-key"] = key
        body["reasoning_effort"] = None  # sarvam-105b reasons by default and that eats max_tokens
    try:
        resp = http.post(f"{s.LLM_BASE_URL.rstrip('/')}/chat/completions", timeout=15, json=body, headers=headers)
    except httpx.HTTPError as e:
        raise LLMUnavailable(type(e).__name__) from e
    if resp.status_code != 200:
        raise LLMUnavailable(f"HTTP {resp.status_code}")
    try:
        return resp.json()["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise LLMInvalid("unexpected response shape") from e


def extract(*, state: str, slots: dict, language: str | None, asking_slot: str | None, transcript: str) -> Extraction:
    messages = [
        {"role": "system", "content": _system_prompt(state, slots, language, asking_slot)},
        {"role": "user", "content": transcript},
    ]
    last: Exception | None = None
    for _ in range(2):  # one retry on invalid JSON
        try:
            return Extraction.model_validate(_parse(_chat(messages)))
        except LLMInvalid as e:
            last = e
        except (ValueError, ValidationError) as e:  # JSONDecodeError and pydantic errors are ValueErrors
            last = e
    raise LLMInvalid("invalid JSON from LLM") from last

import logging

from sqlalchemy.orm import Session

from app.db import SessionRow
from app.flow import engine

# Never log transcripts, phone numbers or audio: only states and error codes.
log = logging.getLogger("janasathi")


def take_turn(db: Session, s: SessionRow, transcript: str, *, silence: bool = False, lang_hint: str | None = None) -> dict:
    """One conversation turn from a transcript: run the engine and persist the session.
    Shared by POST /api/turn and /ws/voice; the caller adds reply audio."""
    result = engine.handle_turn(s, transcript, silence=silence, lang_hint=lang_hint)
    db.commit()
    log.info("turn state=%s error=%s", result["state"], result["error_code"])
    return result

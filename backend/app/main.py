import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from app import config
from app.db import Complaint, SessionRow, get_db, init_db
from app.flow import engine, places, samples
from app.flow import text as T
from app.pdf.render import complaint_pdf
from app.stream import voice
from app.stt import get_stt
from app.stt.base import STTError
from app.tts import get_tts
from app.turn import take_turn

# Never log transcripts, phone numbers or audio: only states and error codes.
log = logging.getLogger("janasathi")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


# Key = client IP. Behind nginx uvicorn --proxy-headers turns X-Forwarded-For into request.client.
limiter = Limiter(key_func=get_remote_address, enabled=config.settings.RATE_LIMIT_ENABLED)
app = FastAPI(title="JanaSathi AI", lifespan=lifespan)
app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
def rate_limited(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        {"detail": "Too many requests, please wait a moment and try again.", "error_code": "RATE_LIMITED"},
        status_code=429,
    )


app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in config.settings.CORS_ORIGINS.split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)


def session_view(s: SessionRow) -> dict:
    return {
        "session_id": s.id,
        "state": s.state,
        "language": s.language,
        "slots": s.slots or {},
        "attempts": s.attempts or {},
        "step": engine.STEPS.get(s.state, 0),
        **engine.view(s),
    }


def get_session_or_404(db: Session, session_id: str) -> SessionRow:
    s = db.get(SessionRow, session_id)
    if s is None:
        raise HTTPException(404, "Session not found")
    return s


# nginx proxies /api/* unchanged, so health is served on both paths.
@app.get("/healthz")
@app.get("/api/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/api/config")
def get_config():
    stt, tts, llm = config.stt_provider(), config.tts_provider(), config.llm_provider()
    return {
        "demo_mode": "mock" in (stt, tts) or llm == "rule-based",
        "stt": stt,
        "tts": tts,
        "llm": llm,
    }


@app.post("/api/session")
@limiter.limit("10/minute")
def create_session(request: Request, db: Session = Depends(get_db)):
    s = SessionRow()
    db.add(s)
    db.commit()
    return session_view(s)


@app.get("/api/session/{session_id}")
def get_session(session_id: str, db: Session = Depends(get_db)):
    return session_view(get_session_or_404(db, session_id))


@app.post("/api/turn")
@limiter.limit("30/minute")
def turn(
    request: Request,
    session_id: str = Form(...),
    text: str | None = Form(None),
    audio: UploadFile | None = File(None),
    silence: bool = Form(False),
    sample: str | None = Form(None),  # "or" | "hinglish": play the next canned line of the scripted demo
    db: Session = Depends(get_db),
):
    s = get_session_or_404(db, session_id)
    transcript, lang_hint = (text or "").strip(), None

    if sample:
        transcript = samples.sample_line(sample, s.state, engine.asking_slot(s))
    elif audio is not None:
        district = (s.slots or {}).get("district", {}).get("value")
        try:
            heard = get_stt().transcribe(
                audio.file.read(), audio.filename, audio.content_type, s.language, places.keyterms(district),
                state=s.state, asking_slot=engine.asking_slot(s),
            )
        except STTError as e:
            log.warning("stt failed: %s", e.code)
            return stt_failure(s, e.code)
        transcript, lang_hint = (heard.transcript or "").strip(), heard.language_code
        silence = silence or not transcript

    result = take_turn(db, s, transcript, silence=silence, lang_hint=lang_hint)
    result["reply_audio"] = get_tts().synthesize(result["reply_text"], result["language"] or "en")
    return result


# Real-time voice (Sarvam streaming STT/TTS). The frontend falls back to POST /api/turn when this is unavailable.
@app.websocket("/ws/voice")
async def ws_voice(ws: WebSocket, session_id: str = ""):
    await voice.serve(ws, session_id)


def stt_failure(s: SessionRow, code: str) -> dict:
    """STT is down or rejected the audio: keep the session as it is and send the user to the typing box."""
    reply = T.say("busy" if code == "STT_BUSY" else "stt_failed", s.language)
    return {
        "transcript": "",
        "reply_text": reply,
        "reply_audio": get_tts().synthesize(reply, s.language or "en"),
        "state": s.state,
        "language": s.language,
        "slots": s.slots or {},
        "needs_confirmation": engine.view(s)["needs_confirmation"],
        "error_code": code,
        "show_typing": True,
        "step": engine.STEPS.get(s.state, 0),
    }


# CLAUDE.md says POST, PROMPTS.md says GET: one handler serves both.
@app.api_route("/api/complaint/{complaint_id}/pdf", methods=["GET", "POST"])
@limiter.limit("20/minute")
def download_pdf(request: Request, complaint_id: str, db: Session = Depends(get_db)):
    c = db.get(Complaint, complaint_id)
    if c is None:
        raise HTTPException(404, "Complaint not found")
    return Response(
        complaint_pdf(c),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="janasathi-complaint-{c.id[:8]}.pdf"'},
    )


@app.post("/api/stt/token")
def stt_token():
    raise HTTPException(501, "Wispr not configured")

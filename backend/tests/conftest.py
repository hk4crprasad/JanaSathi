import os
import tempfile

# Must run before the app is imported. Empty env vars beat any .env file.
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"
for key in ("SARVAM_API_KEY", "LLM_API_KEY", "WISPR_API_KEY"):
    os.environ[key] = ""
os.environ["RATE_LIMIT_ENABLED"] = "false"
for key in ("STT_PROVIDER", "TTS_PROVIDER", "LLM_PROVIDER"):
    os.environ[key] = "auto"

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture()
def client():
    with TestClient(app) as c:  # context manager runs the lifespan (init_db)
        yield c


@pytest.fixture()
def convo():
    """Drive the engine directly: say("text") -> response dict. convo.row is the live session row."""
    from app.db import SessionLocal, SessionRow, init_db
    from app.flow import engine

    init_db()
    with SessionLocal() as db:
        row = SessionRow()
        db.add(row)
        db.commit()

        class Convo:
            def __init__(self):
                self.row, self.db, self.replies = row, db, []

            def say(self, text="", **kw):
                out = engine.handle_turn(row, text, **kw)
                db.commit()
                self.replies.append(out["reply_text"])
                return out

            def play(self, script, limit=12):
                """Run the scripted demo until FINAL or CANCELLED."""
                from app.flow import samples

                out = None
                for _ in range(limit):
                    out = self.say(samples.sample_line(script, row.state, engine.asking_slot(row)))
                    if out["state"] in ("FINAL", "CANCELLED"):
                        break
                return out

        yield Convo()

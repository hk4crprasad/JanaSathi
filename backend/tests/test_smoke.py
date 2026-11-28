def test_healthz(client):
    assert client.get("/healthz").json() == {"status": "ok"}


def test_api_healthz(client):
    assert client.get("/api/healthz").json() == {"status": "ok"}


def test_config_demo_mode_without_keys(client):
    body = client.get("/api/config").json()
    assert body == {"demo_mode": True, "stt": "mock", "tts": "mock", "llm": "rule-based"}


def test_session_create_and_get(client):
    created = client.post("/api/session").json()
    assert created["state"] == "WELCOME"
    assert created["step"] == 0
    assert created["language"] is None
    assert created["slots"] == {} and created["attempts"] == {}
    assert client.get(f"/api/session/{created['session_id']}").json() == created


def test_unknown_session_404(client):
    assert client.get("/api/session/nope").status_code == 404


def test_turn_stub_and_stt_token(client):
    sid = client.post("/api/session").json()["session_id"]
    r = client.post("/api/turn", data={"session_id": sid, "text": "hello"})
    assert r.status_code == 200
    assert r.json()["transcript"] == "hello" and r.json()["state"] == "WELCOME"
    assert client.post("/api/stt/token").status_code == 501

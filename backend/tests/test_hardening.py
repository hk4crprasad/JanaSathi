import json
from pathlib import Path

from app import main, routes
from tests.test_api import new_session, turn
from tests.test_pdf import finalize_demo


def test_every_route_has_url_and_source():
    data = json.loads((Path(main.__file__).parent / "data" / "routes.json").read_text(encoding="utf-8"))["routes"]
    assert len({r["id"] for r in data}) == len(data)
    for r in data:
        assert r["url"].startswith("http") and r["source_url"].startswith("http"), r["id"]
        assert r["name"] and r["name_or"] and r["how"] and r["how_or"] and r["categories"] and r["checked"], r["id"]
    assert any(r["id"] == "cpgrams" and r["url"] == "https://pgportal.gov.in" for r in data)


def test_routes_filter_by_category():
    water = {r["id"] for r in routes.routes_for("water")}
    assert {"cpgrams", "jana-sunani", "basudha-1916"} <= water and "tpcodl" not in water
    power = {r["id"] for r in routes.routes_for("electricity")}
    assert "cpgrams" in power and "tpcodl" in power and "basudha-1916" not in power
    assert {r["id"] for r in routes.routes_for("roads")} == {"cpgrams", "jana-sunani"}


def test_complaint_view_has_pdf_url_and_routes(client):
    c = finalize_demo(client)
    assert c["pdf_url"] == f"/api/complaint/{c['id']}/pdf"
    assert any("pgportal.gov.in" in r["url"] for r in c["routes"])
    assert all(r["source_url"] for r in c["routes"])


def test_rate_limit_returns_429_json(client, monkeypatch):
    monkeypatch.setattr(main.limiter, "enabled", True)
    main.limiter.reset()
    try:
        sid = new_session(client)
        for _ in range(30):
            turn(client, sid, text="")
        r = client.post("/api/turn", data={"session_id": sid, "text": ""})
        assert r.status_code == 429
        assert r.json()["error_code"] == "RATE_LIMITED" and r.json()["detail"]
    finally:
        main.limiter.reset()


def test_cors_preflight_follows_env(client):
    r = client.options(
        "/api/turn", headers={"Origin": "https://example.org", "Access-Control-Request-Method": "POST"}
    )
    assert r.status_code == 200 and r.headers["access-control-allow-origin"] == "*"

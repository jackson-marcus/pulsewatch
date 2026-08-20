"""API contract tests: REST + WebSocket streaming, fully offline."""

from fastapi.testclient import TestClient

from pulsewatch.api.main import create_app


def _client() -> TestClient:
    return TestClient(create_app())


def test_health():
    r = _client().get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert "replay" in body


def test_live_page_served():
    r = _client().get("/live")
    assert r.status_code == 200
    assert "pulsewatch live" in r.text
    assert "/ws/stream" in r.text


def test_ingest_and_alerts_roundtrip():
    client = _client()
    # Warm up a series with stable values, then inject an obvious spike.
    for i in range(70):
        client.post("/ingest", json={"series": "t1", "value": 10.0, "ts": float(i)})
    r = client.post("/ingest", json={"series": "t1", "value": 500.0, "ts": 71.0})
    assert r.status_code == 200
    assert r.json()["max_score"] >= 0.7
    assert r.json()["alerts_emitted"] >= 1

    alerts = client.get("/alerts", params={"series": "t1"}).json()
    assert alerts and alerts[0]["series"] == "t1"


def test_websocket_receives_ingested_points():
    client = _client()
    with client.websocket_connect("/ws/stream") as ws:
        client.post("/ingest", json={"series": "ws1", "value": 5.0, "ts": 1.0})
        message = ws.receive_json()
    assert message["type"] == "point"
    assert message["series"] == "ws1"
    assert "scores" in message


def test_replay_unknown_series_404():
    r = _client().post("/replay/start", json={"series": "not/there.csv"})
    assert r.status_code == 404


def test_ingest_validates_payload():
    r = _client().post("/ingest", json={"series": "", "value": 1.0})
    assert r.status_code == 422

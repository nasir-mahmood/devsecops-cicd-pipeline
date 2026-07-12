from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_root() -> None:
    r = client.get("/")
    assert r.status_code == 200
    assert r.json()["service"] == "devsecops-demo"


def test_healthz() -> None:
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_readyz() -> None:
    r = client.get("/readyz")
    assert r.status_code == 200


def test_metrics_exposes_prometheus_format() -> None:
    # Prime a request so the counter has data
    client.get("/")
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "http_requests_total" in r.text

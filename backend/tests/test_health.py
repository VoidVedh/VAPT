from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["data"]["status"] == "ok"


def test_scanners_disabled_by_default():
    response = client.get("/api/v1/health")

    assert response.json()["data"]["scannerExecutionEnabled"] is False


def test_unknown_endpoint():
    response = client.get("/api/v1/unknown")

    assert response.status_code == 404

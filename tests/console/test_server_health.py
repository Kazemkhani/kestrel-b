from fastapi.testclient import TestClient

from server.app import app


def test_healthz_answers_ok():
    client = TestClient(app)
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_home_shows_stand_in_band_while_bundle_is_a_fixture():
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200
    assert "Silah connects" in response.text

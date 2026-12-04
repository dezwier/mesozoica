def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_ready(client):
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_api_root(client):
    response = client.get("/api/v1/")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "mesozoica-api"
    assert "version" in body


def test_app_version_blocks_nothing_by_default(client):
    response = client.get("/api/v1/config/app-version")
    assert response.status_code == 200
    assert response.json() == {"min_app_version": ""}


def test_app_version_from_env(client, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "min_app_version", "1.2.0")
    assert client.get("/api/v1/config/app-version").json() == {"min_app_version": "1.2.0"}

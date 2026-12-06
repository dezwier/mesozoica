"""Public legal HTML pages used by App Store and Play Store listings."""

from app.main import app


def test_privacy_policy_redirects(client):
    response = client.get("/privacy", follow_redirects=False)
    assert response.status_code == 301
    assert response.headers["location"] == "https://learnfromdata.ai/mesozoica/privacy"


def test_terms_redirects(client):
    response = client.get("/terms", follow_redirects=False)
    assert response.status_code == 301
    assert response.headers["location"] == "https://learnfromdata.ai/mesozoica/terms"


def test_delete_account_redirects(client):
    response = client.get("/delete-account", follow_redirects=False)
    assert response.status_code == 301
    assert response.headers["location"] == "https://learnfromdata.ai/mesozoica/delete-account"


def test_delete_data_redirects(client):
    response = client.get("/delete-data", follow_redirects=False)
    assert response.status_code == 301
    assert response.headers["location"] == "https://learnfromdata.ai/mesozoica/delete-data"


def test_legal_pages_are_not_in_openapi():
    schema = app.openapi()
    paths = schema.get("paths", {})
    for path in ("/privacy", "/terms", "/delete-account", "/delete-data"):
        assert path not in paths


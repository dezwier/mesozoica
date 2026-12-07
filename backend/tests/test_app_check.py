"""App Check (learnfromdata shared/app_check): enforced paths answer 403 once switched on."""

from fastapi.testclient import TestClient
from lfd_app_check import AppCheck

from app.core.app_factory import create_app


def _enforcing_client() -> TestClient:
    app = create_app()
    middleware = next(m for m in app.user_middleware if m.cls is AppCheck)
    middleware.kwargs.update(enforce_now=True, verify=lambda token: {"exp": 4102444800})
    return TestClient(app)


def test_enforced_path_answers_403_without_a_token():
    client = _enforcing_client()
    response = client.post("/api/v1/assistant/ask", json={})
    assert response.status_code == 403
    assert response.json()["code"] == "app_check_failed"


def test_enforced_path_passes_with_a_valid_token_and_others_stay_open():
    client = _enforcing_client()
    # Past App Check: the endpoint's own sign-in check answers instead.
    response = client.post(
        "/api/v1/assistant/ask", json={}, headers={"X-Firebase-AppCheck": "token"}
    )
    assert response.json().get("code") != "app_check_failed"
    assert client.get("/api/v1/").status_code == 200
    assert client.get("/health").status_code == 200

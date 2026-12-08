"""The shared admin pages (lfd-admin): Users and Ops, through the admin gateway key."""

import pytest
from fastapi.testclient import TestClient
from lfd_jobs.runlog import runs_table
from sqlalchemy import MetaData

import app.core.config as _config
from app.core.database import engine
from tests.conftest import register_user

KEY = "gateway-test-key-0123456789"
BASE = "/api/v1/admin/lfd"


@pytest.fixture
def gateway(client: TestClient, monkeypatch):
    runs_table(MetaData()).create(engine, checkfirst=True)  # Postgres has it from the baseline
    monkeypatch.setattr(_config.settings, "admin_gateway_key", KEY)
    monkeypatch.setattr(_config.settings, "admin_gateway_user_email", "")
    client.headers["X-Admin-Gateway-Key"] = KEY
    return client


def test_only_the_gateway_gets_in(client: TestClient, monkeypatch):
    monkeypatch.setattr(_config.settings, "admin_gateway_key", KEY)
    assert client.get(f"{BASE}/users").status_code == 401
    assert client.get(f"{BASE}/users", headers={"X-Admin-Gateway-Key": "wrong"}).status_code == 401
    monkeypatch.setattr(_config.settings, "admin_gateway_key", "")
    assert client.get(f"{BASE}/users", headers={"X-Admin-Gateway-Key": ""}).status_code == 401


def test_users(gateway: TestClient):
    register_user("rex", "rex@example.com", full_name="Dr. Rex")
    body = gateway.get(f"{BASE}/users", params={"search": "rex@"}).json()
    assert body["total"] == 1 and body["has_admin"] is True
    item = body["items"][0]
    assert item["name"] == "Dr. Rex" and item["columns"]["Username"] == "rex"


def test_ops_edits_scheduled_jobs(gateway: TestClient):
    body = gateway.get(f"{BASE}/ops").json()
    assert body["editable"] is True and isinstance(body["queue"], dict)
    job = body["scheduled"][0]
    assert job["custom"] is False and job["default"]["schedule"] == job["schedule"]

    entry = {"enabled": not job["enabled"], "schedule": "7 3 * * *", "params": job["params"]}
    assert gateway.put(f"{BASE}/ops/scheduled/{job['id']}", json=entry).status_code == 200
    again = next(j for j in gateway.get(f"{BASE}/ops").json()["scheduled"] if j["id"] == job["id"])
    assert (again["schedule"], again["enabled"], again["custom"]) == ("7 3 * * *", entry["enabled"], True)

    # The cron runner loads the same settings.
    from app.features.ingestion.runner import build_scheduler

    assert build_scheduler().job(job["id"]).schedule == "7 3 * * *"
    assert gateway.delete(f"{BASE}/ops/scheduled/{job['id']}").status_code == 204
    assert build_scheduler().job(job["id"]).schedule == job["default"]["schedule"]


def test_analytics_events_reach_the_admin(gateway: TestClient):
    from app.core.analytics import analytics

    token = register_user("rex", "rex@example.com")["access_token"]
    key = gateway.headers.pop("X-Admin-Gateway-Key")  # the phone has no gateway key
    events = "/api/v1/analytics/events"
    before = gateway.post(events, json={"events": [{"name": "app_open"}], "install_id": "abc"})
    assert before.json() == {"saved": 1}
    signed_in = gateway.post(
        events, json={"events": [{"name": "app_open"}]}, headers={"Authorization": f"Bearer {token}"}
    )
    assert signed_in.json() == {"saved": 1}
    stale = gateway.post(
        events, json={"events": [{"name": "app_open"}], "install_id": "abc"}, headers={"Authorization": "Bearer x"}
    )
    assert stale.status_code == 200  # a bad token counts under the install, never 401
    assert gateway.post(events, json={"events": [{"name": "Bad"}], "install_id": "abc"}).status_code == 422
    gateway.headers["X-Admin-Gateway-Key"] = key

    active = gateway.get(f"{BASE}/analytics/active", params={"days": 30})
    assert active.status_code == 200 and active.json()["dau"] >= 2
    assert analytics.forget("i:abc") == 2

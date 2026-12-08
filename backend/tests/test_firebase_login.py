"""POST /auth/firebase: uid is the identity, pre-Firebase users are claimed, email_in_use, email sync."""

import pytest
from fastapi.testclient import TestClient
from lfd_account import Claims
from sqlmodel import Session, select

from app.features.accounts.models.user import User

URL = "/api/v1/auth/firebase"


@pytest.fixture
def claims(monkeypatch):
    state: dict = {}
    monkeypatch.setattr(
        "lfd_account.firebase.verify_id_token",
        lambda _token: Claims(uid=state["uid"], email=state["email"],
                              email_verified=state["email_verified"], name=state.get("name")),
    )
    return state


def _set(state, uid, email, verified=True, name=None):
    state.clear()
    state.update(uid=uid, email=email, email_verified=verified, name=name, picture=None,
                 sign_in_provider="google")


def _seed(session: Session, username, email, uid=None) -> int:
    user = User(username=username, email=email, firebase_uid=uid)
    session.add(user)
    session.commit()
    return user.id


def test_new_uid_creates_user(client: TestClient, session: Session, claims):
    _set(claims, "uid-1", "ann@example.com", name="Ann")
    response = client.post(URL, json={"id_token": "t"})
    assert response.status_code == 200
    body = response.json()
    assert body["access_token"]
    assert body["user"]["username"] == "ann"
    assert body["user"]["display_name"] == "Ann"
    # Same uid again signs in to the same user.
    assert client.post(URL, json={"id_token": "t"}).json()["user"]["id"] == body["user"]["id"]


def test_username_is_made_unique(client: TestClient, session: Session, claims):
    _seed(session, "rex", "other@example.com", uid="uid-x")
    _set(claims, "uid-2", "rex@example.com")
    assert client.post(URL, json={"id_token": "t"}).json()["user"]["username"] == "rex1"


def test_pre_firebase_user_is_claimed_on_verified_email(client: TestClient, session: Session, claims):
    user_id = _seed(session, "old", "old@example.com")
    _set(claims, "uid-old", "old@example.com")
    assert client.post(URL, json={"id_token": "t"}).json()["user"]["id"] == user_id
    session.expire_all()
    assert session.get(User, user_id).firebase_uid == "uid-old"


def test_unverified_or_taken_email_is_409(client: TestClient, session: Session, claims):
    _seed(session, "a", "a@example.com")
    _seed(session, "b", "b@example.com", uid="uid-b")
    _set(claims, "uid-new", "a@example.com", verified=False)
    response = client.post(URL, json={"id_token": "t"})
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "email_in_use"
    _set(claims, "uid-new", "b@example.com")
    assert client.post(URL, json={"id_token": "t"}).status_code == 409


def test_verified_email_change_is_synced(client: TestClient, session: Session, claims):
    user_id = _seed(session, "c", "before@example.com", uid="uid-c")
    _set(claims, "uid-c", "after@example.com", verified=False)
    client.post(URL, json={"id_token": "t"})
    session.expire_all()
    assert session.get(User, user_id).email == "before@example.com"
    _set(claims, "uid-c", "after@example.com")
    client.post(URL, json={"id_token": "t"})
    session.expire_all()
    assert session.exec(select(User).where(User.id == user_id)).one().email == "after@example.com"


def test_removed_legacy_routes_are_gone(client: TestClient):
    for method, path in [
        ("post", "/api/v1/auth/login"),
        ("post", "/api/v1/auth/register"),
        ("get", "/api/v1/auth/linked-accounts"),
        ("post", "/api/v1/auth/link/google"),
        ("post", "/api/v1/auth/delete-data"),
        ("delete", "/api/v1/auth/delete-account"),
    ]:
        assert getattr(client, method)(path).status_code in (404, 405), path


def test_make_admin_row_is_claimed_on_first_sign_in(client: TestClient, session: Session, claims):
    from scripts.make_admin import make_admin

    user, created = make_admin(session, "Boss@Example.com")
    assert created and user.is_admin and user.firebase_uid is None
    again, created_again = make_admin(session, "boss@example.com")
    assert again.id == user.id and not created_again

    _set(claims, "uid-boss", "boss@example.com")
    body = client.post(URL, json={"id_token": "t"}).json()
    assert body["user"]["id"] == user.id
    assert body["user"]["is_admin"] is True

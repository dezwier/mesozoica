"""Auth, profile, and friends API tests."""

from __future__ import annotations

from conftest import register_user
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.features.accounts.models.user import User


def _register_user(client: TestClient, username: str, email: str) -> dict:
    return register_user(username, email)


def test_get_my_profile(client: TestClient):
    registered = _register_user(client, "profile_user", "profile@example.com")
    token = registered["access_token"]
    response = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "profile_user"
    assert body["actual_dinosaurs_count"] == 0
    assert body["actual_fossils_count"] == 0
    assert body["actual_sites_count"] == 0


def test_profile_collection_counts_from_link_tables(
    client: TestClient, session: Session
):
    from decimal import Decimal

    from app.features.sites.models.site import Site
    from app.features.sites.models.site_type import SiteType
    from app.features.sites.models.user_site import (
        USER_SITE_ROLE_DISCOVERER,
        USER_SITE_ROLE_DOCUMENTER,
        UserSite,
    )
    from app.features.specimens.models.dinosaur import Dinosaur
    from app.features.specimens.models.dinosaur_type import DinosaurType
    from app.features.specimens.models.fossil import Fossil
    from app.features.specimens.models.user_dinosaur import (
        USER_DINOSAUR_ROLE_MODELLED,
        UserDinosaur,
    )
    from app.features.specimens.models.user_fossil import USER_FOSSIL_ROLE_IN_SITU, UserFossil

    registered = _register_user(client, "collector", "collector@example.com")
    user_id = registered["user"]["id"]
    token = registered["access_token"]

    site_type = SiteType(period="cretaceous", rock_type="sandstone")
    session.add(site_type)
    session.commit()
    session.refresh(site_type)

    session.add(
        Site(
            site_id=91001,
            latitude=Decimal("45.0"),
            longitude=Decimal("-110.0"),
            rock_type="sandstone",
            period="cretaceous",
            site_type_id=site_type.id,
        )
    )
    session.add(
        Site(
            site_id=91002,
            latitude=Decimal("46.0"),
            longitude=Decimal("-111.0"),
            rock_type="sandstone",
            period="cretaceous",
            site_type_id=site_type.id,
        )
    )
    dino_type_a = DinosaurType(
        name="Tyrannosaurus",
        wikipedia_page_id=91001,
        wikipedia_title="Tyrannosaurus",
    )
    dino_type_b = DinosaurType(
        name="Triceratops",
        wikipedia_page_id=91002,
        wikipedia_title="Triceratops",
    )
    session.add(dino_type_a)
    session.add(dino_type_b)
    session.commit()
    session.refresh(dino_type_a)
    session.refresh(dino_type_b)

    occurrence_a = Dinosaur(dinosaur_type_id=dino_type_a.id)
    session.add(occurrence_a)
    session.commit()
    session.refresh(occurrence_a)

    fossil_a = Fossil(
        id=91001, dinosaur_id=dino_type_a.id, identified_name="T. rex tooth"
    )
    fossil_b = Fossil(
        id=91002, dinosaur_id=dino_type_b.id, identified_name="Triceratops horn"
    )
    session.add(fossil_a)
    session.add(fossil_b)
    session.commit()

    # Two roles on the same site → still one unique site.
    session.add(
        UserSite(
            user_id=user_id,
            site_id=91001,
            role=USER_SITE_ROLE_DISCOVERER,
        )
    )
    session.add(
        UserSite(
            user_id=user_id,
            site_id=91001,
            role=USER_SITE_ROLE_DOCUMENTER,
        )
    )
    session.add(
        UserSite(
            user_id=user_id,
            site_id=91002,
            role=USER_SITE_ROLE_DISCOVERER,
        )
    )
    session.add(
        UserFossil(
            user_id=user_id,
            fossil_id=91001,
            role=USER_FOSSIL_ROLE_IN_SITU,
        )
    )
    session.add(
        UserFossil(
            user_id=user_id,
            fossil_id=91002,
            role=USER_FOSSIL_ROLE_IN_SITU,
        )
    )
    session.add(
        UserDinosaur(
            user_id=user_id,
            dinosaur_id=occurrence_a.id,
            role=USER_DINOSAUR_ROLE_MODELLED,
        )
    )
    session.commit()

    response = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["actual_sites_count"] == 2
    assert body["actual_fossils_count"] == 2
    assert body["actual_dinosaurs_count"] == 1

    other = _register_user(client, "other_collector", "other@example.com")
    other_me = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {other['access_token']}"},
    )
    assert other_me.status_code == 200
    other_body = other_me.json()
    assert other_body["actual_sites_count"] == 0
    assert other_body["actual_fossils_count"] == 0
    assert other_body["actual_dinosaurs_count"] == 0

    user_a = _register_user(client, "alice", "alice@example.com")
    user_b = _register_user(client, "bob", "bob@example.com")

    list_response = client.get(
        "/api/v1/users/list",
        headers={"Authorization": f"Bearer {user_a['access_token']}"},
    )
    assert list_response.status_code == 200
    assert list_response.json()["total"] >= 2

    bob_id = user_b["user"]["id"]
    request_response = client.post(
        "/api/v1/user-relationships/friend-request",
        headers={"Authorization": f"Bearer {user_a['access_token']}"},
        json={"target_user_id": bob_id},
    )
    assert request_response.status_code == 200
    assert request_response.json()["relationship_type"] == "friend_pending"

    rel = client.get(
        f"/api/v1/user-relationships/{bob_id}",
        headers={"Authorization": f"Bearer {user_a['access_token']}"},
    )
    assert rel.status_code == 200
    assert rel.json()["relationship_type"] == "friend_pending"

    alice_id = user_a["user"]["id"]
    accept = client.post(
        f"/api/v1/user-relationships/friend-request/{alice_id}/accept",
        headers={"Authorization": f"Bearer {user_b['access_token']}"},
    )
    assert accept.status_code == 200
    assert accept.json()["relationship_type"] == "friend"

    friends = client.get(
        "/api/v1/user-relationships/friends/me/list",
        headers={"Authorization": f"Bearer {user_a['access_token']}"},
    )
    assert friends.status_code == 200
    assert friends.json()["total"] == 1


def test_get_self_relationship(client: TestClient):
    registered = _register_user(client, "self_user", "self@example.com")
    user_id = registered["user"]["id"]
    response = client.get(
        f"/api/v1/user-relationships/{user_id}",
        headers={"Authorization": f"Bearer {registered['access_token']}"},
    )
    assert response.status_code == 200
    assert response.json()["relationship_type"] == "self"


def test_public_profile(client: TestClient):
    registered = _register_user(client, "public_user", "public@example.com")
    user_id = registered["user"]["id"]
    other = _register_user(client, "viewer", "viewer@example.com")
    response = client.get(
        f"/api/v1/users/{user_id}/profile",
        headers={"Authorization": f"Bearer {other['access_token']}"},
    )
    assert response.status_code == 200
    assert response.json()["username"] == "public_user"


def test_public_profile_hides_email_and_admin_flag(client: TestClient, session: Session):
    """Another user's profile is public; their email and admin role are not (ids are sequential)."""
    registered = _register_user(client, "admin_user", "admin@example.com")
    user = session.get(User, registered["user"]["id"])
    user.is_admin = True
    session.add(user)
    session.commit()
    other = _register_user(client, "curious", "curious@example.com")
    body = client.get(
        f"/api/v1/users/{user.id}/profile",
        headers={"Authorization": f"Bearer {other['access_token']}"},
    ).json()
    assert body["username"] == "admin_user"
    assert body["email"] == ""  # kept as a string: released app builds read it
    assert body["is_admin"] is False

    own = client.get(
        f"/api/v1/users/{user.id}/profile",
        headers={"Authorization": f"Bearer {registered['access_token']}"},
    ).json()
    assert own["email"] == "admin@example.com"
    assert own["is_admin"] is True


def test_update_profile_username(client: TestClient):
    registered = _register_user(client, "oldname", "old@example.com")
    token = registered["access_token"]
    response = client.patch(
        "/api/v1/auth/update-profile",
        headers={"Authorization": f"Bearer {token}"},
        json={"full_name": "Old Name Updated"},
    )
    assert response.status_code == 200
    assert response.json()["user"]["full_name"] == "Old Name Updated"


def test_delete_data_requires_auth(client: TestClient):
    assert client.delete("/api/v1/account/data").status_code in (401, 403)


def _seed_progress(client: TestClient, session: Session):
    from decimal import Decimal

    from app.features.sites.models.site import Site
    from app.features.sites.models.site_type import SiteType
    from app.features.sites.models.user_site import USER_SITE_ROLE_DISCOVERER, UserSite
    from app.features.specimens.models.dinosaur import Dinosaur
    from app.features.specimens.models.dinosaur_type import DinosaurType
    from app.features.specimens.models.fossil import Fossil
    from app.features.specimens.models.user_dinosaur import (
        USER_DINOSAUR_ROLE_MODELLED,
        UserDinosaur,
    )
    from app.features.specimens.models.user_fossil import USER_FOSSIL_ROLE_IN_SITU, UserFossil

    user_a = _register_user(client, "wipe_a", "wipe_a@example.com")
    user_b = _register_user(client, "wipe_b", "wipe_b@example.com")
    a_id = user_a["user"]["id"]
    b_id = user_b["user"]["id"]

    site_type = SiteType(period="jurassic", rock_type="limestone")
    session.add(site_type)
    session.commit()
    session.refresh(site_type)

    session.add(
        Site(
            site_id=92001,
            latitude=Decimal("40.0"),
            longitude=Decimal("-105.0"),
            rock_type="limestone",
            period="jurassic",
            site_type_id=site_type.id,
        )
    )
    session.add(
        Site(
            site_id=92002,
            latitude=Decimal("41.0"),
            longitude=Decimal("-106.0"),
            rock_type="limestone",
            period="jurassic",
            site_type_id=site_type.id,
        )
    )
    dino_type = DinosaurType(
        name="Stegosaurus",
        wikipedia_page_id=92001,
        wikipedia_title="Stegosaurus",
    )
    session.add(dino_type)
    session.commit()
    session.refresh(dino_type)

    occurrence = Dinosaur(dinosaur_type_id=dino_type.id)
    session.add(occurrence)
    session.commit()
    session.refresh(occurrence)

    fossil = Fossil(
        id=92001, dinosaur_id=dino_type.id, identified_name="Stegosaurus plate"
    )
    session.add(fossil)
    session.commit()

    for uid in (a_id, b_id):
        session.add(
            UserSite(
                user_id=uid,
                site_id=92001,
                role=USER_SITE_ROLE_DISCOVERER,
            )
        )
        session.add(
            UserSite(
                user_id=uid,
                site_id=92002,
                role=USER_SITE_ROLE_DISCOVERER,
            )
        )
        session.add(
            UserFossil(
                user_id=uid,
                fossil_id=92001,
                role=USER_FOSSIL_ROLE_IN_SITU,
            )
        )
        session.add(
            UserDinosaur(
                user_id=uid,
                dinosaur_id=occurrence.id,
                role=USER_DINOSAUR_ROLE_MODELLED,
            )
        )
    session.commit()

    return user_a, user_b


def _progress_counts(session: Session, user_id: int) -> tuple[int, int, int]:
    from sqlmodel import col, select

    from app.features.sites.models.user_site import UserSite
    from app.features.specimens.models.user_dinosaur import UserDinosaur
    from app.features.specimens.models.user_fossil import UserFossil

    return tuple(
        len(session.exec(select(model).where(col(model.user_id) == user_id)).all())
        for model in (UserSite, UserFossil, UserDinosaur)
    )


def test_delete_data_wipes_progress_and_is_scoped(client: TestClient, session: Session):
    from app.features.progression.application import set_skill_xp, sync_career_from_skills

    user_a, user_b = _seed_progress(client, session)
    a_id, b_id = user_a["user"]["id"], user_b["user"]["id"]
    user = session.get(User, a_id)
    set_skill_xp(user, "field_survey", 120)
    sync_career_from_skills(user)
    user.total_distance_m = 5000.0
    session.add(user)
    session.commit()

    headers = {"Authorization": f"Bearer {user_a['access_token']}"}
    assert client.delete("/api/v1/account/data", headers=headers).status_code == 204

    session.expire_all()
    assert _progress_counts(session, a_id) == (0, 0, 0)
    assert _progress_counts(session, b_id) == (2, 1, 1)
    user = session.get(User, a_id)
    assert user is not None and user.xp == 0 and user.level == 1
    assert user.skill_breakdown == {}
    assert user.total_distance_m == 0.0

    me = client.get("/api/v1/users/me", headers=headers).json()
    assert (me["actual_sites_count"], me["actual_fossils_count"], me["actual_dinosaurs_count"]) == (0, 0, 0)

    # Idempotent.
    assert client.delete("/api/v1/account/data", headers=headers).status_code == 204


def test_delete_account_removes_user_and_rows(client: TestClient, session: Session, monkeypatch):
    from sqlmodel import select

    from app.features.accounts.models.user_device_token import UserDeviceToken
    from app.features.accounts.models.user_notification import UserNotification

    deleted_uids: list[str] = []
    row_left_at_firebase: list[object] = []
    user_a, user_b = _seed_progress(client, session)
    a_id, b_id = user_a["user"]["id"], user_b["user"]["id"]

    def delete_firebase(uid):  # Firebase goes last (lfd-account SPEC): the rows are committed by then
        with Session(session.get_bind()) as other:
            row_left_at_firebase.append(other.get(User, a_id))
        deleted_uids.append(uid)

    monkeypatch.setattr(
        "app.features.accounts.application.users.delete_user_after_rows", delete_firebase
    )
    session.add(UserDeviceToken(user_id=a_id, token="tok-a", platform="ios"))
    session.add(UserNotification(user_id=a_id, type="friend_request", actor_user_id=b_id))
    session.add(UserNotification(user_id=b_id, type="friend_request", actor_user_id=a_id))
    session.commit()

    headers = {"Authorization": f"Bearer {user_a['access_token']}"}
    assert client.delete("/api/v1/account", headers=headers).status_code == 204

    session.expire_all()
    assert session.get(User, a_id) is None
    assert deleted_uids == ["uid-wipe_a"]
    assert row_left_at_firebase == [None]
    assert _progress_counts(session, b_id) == (2, 1, 1)
    assert session.exec(select(UserDeviceToken)).all() == []
    remaining = session.exec(select(UserNotification)).all()
    # Notifications the deleted user caused (e.g. their friend request) go too.
    assert remaining == []


def test_every_user_payload_has_the_fallback_avatar_until_one_is_picked(client: TestClient):
    """lfd-account SPEC, Avatars: no photo, a stored id or fallback_avatar(user id)."""
    from lfd_account import fallback_avatar

    registered = _register_user(client, "no_pick", "nopick@example.com")
    user_id = registered["user"]["id"]
    headers = {"Authorization": f"Bearer {registered['access_token']}"}
    expected = fallback_avatar(user_id)

    assert registered["user"]["avatar"] == expected
    me = client.get("/api/v1/users/me", headers=headers).json()
    assert me["avatar"] == expected
    assert "image_url" not in me
    profile = client.get(f"/api/v1/users/{user_id}/profile", headers=headers).json()
    assert profile["avatar"] == expected
    listed = client.get("/api/v1/users/list", headers=headers).json()["items"]
    assert [entry["avatar"] for entry in listed if entry["id"] == user_id] == [expected]


def test_update_profile_sets_a_known_avatar_and_refuses_others(client: TestClient, session: Session):
    registered = _register_user(client, "picker", "picker@example.com")
    user_id = registered["user"]["id"]
    headers = {"Authorization": f"Bearer {registered['access_token']}"}

    response = client.patch("/api/v1/auth/update-profile", headers=headers, json={"avatar": "a07"})
    assert response.status_code == 200, response.text
    assert response.json()["user"]["avatar"] == "a07"
    assert session.get(User, user_id).avatar == "a07"

    for bad in ("a25", "a00", "photo.png", "", "A07"):
        response = client.patch("/api/v1/auth/update-profile", headers=headers, json={"avatar": bad})
        assert response.status_code == 422, bad

    # Other fields alone leave the avatar as it was.
    response = client.patch("/api/v1/auth/update-profile", headers=headers, json={"full_name": "Ada"})
    assert response.json()["user"]["avatar"] == "a07"

    viewer = _register_user(client, "viewer2", "viewer2@example.com")
    seen = client.get(
        f"/api/v1/users/{user_id}/profile",
        headers={"Authorization": f"Bearer {viewer['access_token']}"},
    ).json()
    assert seen["avatar"] == "a07"


def test_profile_photo_upload_is_gone(client: TestClient):
    registered = _register_user(client, "nophoto", "nophoto@example.com")
    response = client.post(
        "/api/v1/auth/upload-profile-image",
        files={"file": ("p.png", b"png", "image/png")},
        headers={"Authorization": f"Bearer {registered['access_token']}"},
    )
    assert response.status_code in (404, 405)

"""User profile and directory helpers."""

from __future__ import annotations

from sqlalchemy import delete, func, update
from sqlalchemy.orm.attributes import flag_modified
from sqlmodel import Session, col, select
from lfd_account import delete_user as delete_firebase_user

from app.models.user import User
from app.models.user_dinosaur import UserDinosaur
from app.models.user_fossil import UserFossil
from app.models.user_site import UserSite
from app.schemas.auth import UserListEntry, UserProfileResponse, UserResponse
from app.features.progression.public import sync_career_from_skills
from app.features.progression.public import empty_skill_xp


def collection_counts(session: Session, user_id: int) -> dict[str, int]:
    """Unique sites / fossils / dinosaurs linked to the user."""
    sites = session.exec(
        select(func.count(func.distinct(UserSite.site_id))).where(
            col(UserSite.user_id) == user_id
        )
    ).one()
    fossils = session.exec(
        select(func.count(func.distinct(UserFossil.fossil_id))).where(
            col(UserFossil.user_id) == user_id
        )
    ).one()
    dinosaurs = session.exec(
        select(func.count(func.distinct(UserDinosaur.dinosaur_id))).where(
            col(UserDinosaur.user_id) == user_id
        )
    ).one()
    return {
        "actual_sites_count": int(sites or 0),
        "actual_fossils_count": int(fossils or 0),
        "actual_dinosaurs_count": int(dinosaurs or 0),
    }


def user_to_response(user: User) -> UserResponse:
    from app.schemas.auth import CareerState, SkillState
    from app.features.progression.public import all_skill_states, career_state

    display = user.display_name or user.full_name or user.username
    career = career_state(user)
    skills = [SkillState(**state) for state in all_skill_states(user)]
    breakdown = dict(user.skill_breakdown or {})
    return UserResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        created_at=user.created_at.isoformat(),
        full_name=user.full_name,
        image_url=user.image_url,
        display_name=display,
        specialization=user.specialization,
        years_of_experience=user.years_of_experience,
        notable_discovery=user.notable_discovery,
        favorite_era=user.favorite_era,
        xp=career["xp"],
        level=career["level"],
        achievements=list(user.achievements or []),
        bio=user.bio,
        current_location=user.current_location,
        is_subscriber=False,
        is_admin=user.is_admin,
        total_distance_m=float(user.total_distance_m or 0.0),
        weekly_distance_m=float(user.weekly_distance_m or 0.0),
        active_distance_m=float(user.active_distance_m or 0.0),
        active_weekly_distance_m=float(user.active_weekly_distance_m or 0.0),
        distance_week_start=user.distance_week_start,
        distance_synced_at=(
            user.distance_synced_at.isoformat()
            if user.distance_synced_at is not None
            else None
        ),
        career_title=career["title"],
        skills=skills,
        career=CareerState(**career),
        skill_breakdown=breakdown,
    )


def user_to_profile_response(session: Session, user: User) -> UserProfileResponse:
    counts = collection_counts(session, user.id)
    base = user_to_response(user).model_dump()
    return UserProfileResponse(**base, **counts)


def user_to_list_entry(session: Session, user: User) -> UserListEntry:
    from app.features.progression.public import career_state

    counts = collection_counts(session, user.id)
    career = career_state(user)
    return UserListEntry(
        id=user.id,
        username=user.username,
        display_name=user.display_name or user.full_name or user.username,
        full_name=user.full_name,
        image_url=user.image_url,
        level=career["level"],
        **counts,
    )


def delete_user_data(session: Session, user: User) -> None:
    """Delete everything the user collected or earned; keep the account, profile and friends."""
    from app.models.tool_session import ToolSession
    from app.models.tool_session_event import ToolSessionEvent
    from app.models.user_tool import UserTool

    session_ids = select(ToolSession.id).where(col(ToolSession.user_id) == user.id)
    # user_site.tool_session_id is SET NULL; clear the rest explicitly so it works without FK cascades too.
    session.exec(delete(UserSite).where(col(UserSite.user_id) == user.id))
    session.exec(delete(ToolSessionEvent).where(col(ToolSessionEvent.session_id).in_(session_ids)))
    session.exec(delete(ToolSession).where(col(ToolSession.user_id) == user.id))
    for model in (UserFossil, UserDinosaur, UserTool):
        session.exec(delete(model).where(col(model.user_id) == user.id))

    user.skill_xp = empty_skill_xp()
    user.skill_breakdown = {}
    flag_modified(user, "skill_xp")
    flag_modified(user, "skill_breakdown")
    sync_career_from_skills(user)
    user.total_distance_m = 0.0
    user.weekly_distance_m = 0.0
    user.active_distance_m = 0.0
    user.active_weekly_distance_m = 0.0
    user.distance_week_start = None
    user.distance_synced_at = None
    session.add(user)
    session.commit()


def delete_user_account(session: Session, user: User) -> None:
    """Delete the Firebase user, then the user and all their rows.

    Firebase goes first (SPEC.md): if it fails, nothing is deleted and the user can retry.
    """
    from app.models.user_device_token import UserDeviceToken
    from app.models.user_notification import UserNotification
    from app.models.user_user import UserUser

    from app.features.accounts.application.user_images import delete_user_image_file

    delete_firebase_user(user.firebase_uid)
    from app.core.llm import get_llm

    get_llm().store.forget_user(user.id)  # AI cost rows stay, without the user
    image_url = user.image_url
    delete_user_data(session, user)
    session.exec(delete(UserDeviceToken).where(col(UserDeviceToken.user_id) == user.id))
    session.exec(delete(UserNotification).where(col(UserNotification.user_id) == user.id))
    session.exec(
        update(UserNotification)
        .where(col(UserNotification.actor_user_id) == user.id)
        .values(actor_user_id=None)
    )
    session.exec(
        delete(UserUser).where(
            (col(UserUser.user_id1) == user.id)
            | (col(UserUser.user_id2) == user.id)
            | (col(UserUser.action_user_id) == user.id)
        )
    )
    session.delete(user)
    session.commit()
    delete_user_image_file(image_url)

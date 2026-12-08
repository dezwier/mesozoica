"""Retroactive skill XP from discoveries + walked distance."""

from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm.attributes import flag_modified
from sqlmodel import Session, col, select

from app.features.accounts.public import User
from app.features.game_config.public import get_game_config
from app.features.progression.application.award import (
    passive_meters,
    sync_career_from_skills,
    whole_10m,
    whole_100m,
)
from app.features.progression.application.skills import empty_skill_xp, skill_ids
from app.features.sites.public import USER_SITE_ROLE_DISCOVERER, UserSite
from app.features.specimens.public import USER_FOSSIL_ROLE_IN_SITU, UserFossil


def _discoverer_site_count(session: Session, user_id: int) -> int:
    count = session.exec(
        select(func.count()).select_from(UserSite).where(
            col(UserSite.user_id) == user_id,
            col(UserSite.role) == USER_SITE_ROLE_DISCOVERER,
        )
    ).one()
    return int(count or 0)


def _discoverer_fossil_count(session: Session, user_id: int) -> int:
    count = session.exec(
        select(func.count()).select_from(UserFossil).where(
            col(UserFossil.user_id) == user_id,
            col(UserFossil.role) == USER_FOSSIL_ROLE_IN_SITU,
        )
    ).one()
    return int(count or 0)


def compute_skill_xp_from_history(
    *,
    site_count: int,
    fossil_count: int,
    total_distance_m: float,
    active_distance_m: float,
) -> tuple[dict[str, int], dict[str, dict[str, int]]]:
    """Return (skill_xp, skill_breakdown) from historical activity."""
    site_cfg = get_game_config().site_discovery
    fossil_cfg = get_game_config().fossil_detection
    site_xp = int(round(float(site_cfg.discover_site_xp)))
    fossil_xp = int(
        round(float(fossil_cfg.main_params.get("locate_fossil_in_situ_xp", 20)))
    )
    active_xp = int(round(float(site_cfg.explore_100m_actively_xp)))
    passive_xp_per_100m = float(site_cfg.explore_100m_passively_xp)
    from_sites = int(site_count) * site_xp
    from_fossils = int(fossil_count) * fossil_xp
    active_batches = whole_100m(active_distance_m)
    # Pro-rata: XP/10 m = rate_per_100m / 10 (10 XP/100 m → 1 XP per 10 m).
    passive_10m = whole_10m(passive_meters(total_distance_m, active_distance_m))
    from_active = active_batches * active_xp
    from_passive = int(round(passive_10m * (passive_xp_per_100m / 10.0)))

    skill_xp = empty_skill_xp()
    skill_xp["field_survey"] = from_sites + from_active + from_passive
    skill_xp["bone_quarry"] = from_fossils

    breakdown: dict[str, dict[str, int]] = {}
    site_breakdown: dict[str, int] = {}
    if from_sites:
        site_breakdown["discover_site"] = from_sites
    if from_active:
        site_breakdown["explore_100m_actively"] = from_active
    if from_passive:
        site_breakdown["explore_100m_passively"] = from_passive
    if site_breakdown:
        breakdown["field_survey"] = site_breakdown
    if from_fossils:
        breakdown["bone_quarry"] = {"locate_fossil_in_situ": from_fossils}

    return skill_xp, breakdown


def backfill_user_levels(session: Session, user: User) -> User:
    """Overwrite skill XP from historical discoveries + distance; sync career."""
    uid = int(user.id)
    sites = _discoverer_site_count(session, uid)
    fossils = _discoverer_fossil_count(session, uid)
    skill_xp, breakdown = compute_skill_xp_from_history(
        site_count=sites,
        fossil_count=fossils,
        total_distance_m=float(user.total_distance_m or 0.0),
        active_distance_m=float(user.active_distance_m or 0.0),
    )
    # Ensure every configured skill key exists.
    for skill_id in skill_ids():
        skill_xp.setdefault(skill_id, 0)
    user.skill_xp = dict(skill_xp)
    user.skill_breakdown = dict(breakdown)
    flag_modified(user, "skill_xp")
    flag_modified(user, "skill_breakdown")
    sync_career_from_skills(user)
    session.add(user)
    return user


def backfill_all_users(session: Session, *, commit: bool = True) -> int:
    """Backfill every user. Returns count processed."""
    users = session.exec(select(User)).all()
    for user in users:
        backfill_user_levels(session, user)
    if commit:
        session.commit()
    else:
        session.flush()
    return len(users)

"""User account and paleontology profile. Owned by the accounts feature."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(SQLModel, table=True):
    """App user and paleontology profile. Credentials live in Firebase (firebase_uid)."""

    __tablename__ = "user"

    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True, max_length=50)
    email: str = Field(unique=True, index=True, max_length=255)
    firebase_uid: Optional[str] = Field(default=None, unique=True, index=True)
    created_at: datetime = Field(default_factory=_utc_now)

    full_name: Optional[str] = Field(default=None, max_length=200)
    # One of the shared avatars (lfd_account AVATAR_IDS); None until the user picks one.
    avatar: Optional[str] = Field(default=None, max_length=8)

    display_name: str = Field(default="Paleontologist", max_length=200)
    specialization: str = Field(default="Paleontologist", max_length=200)
    years_of_experience: int = Field(default=0)
    notable_discovery: str = Field(default="", max_length=500)
    favorite_era: str = Field(default="", max_length=200)
    xp: int = Field(default=0)
    level: int = Field(default=1)
    achievements: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    bio: str = Field(default="", max_length=2000)
    current_location: str = Field(default="", max_length=200)
    is_admin: bool = Field(default=False)

    # Skill XP (RuneScape-style). Career xp = sum of skills; career level 1–120.
    skill_xp: dict[str, int] = Field(
        default_factory=dict, sa_column=Column(JSON, nullable=False)
    )
    skill_breakdown: dict[str, dict[str, int]] = Field(
        default_factory=dict, sa_column=Column(JSON, nullable=False)
    )

    # Walked distance (meters): total = GPS open + Health closed gaps;
    # active = GPS while app open only.
    total_distance_m: float = Field(default=0.0)
    weekly_distance_m: float = Field(default=0.0)
    active_distance_m: float = Field(default=0.0)
    active_weekly_distance_m: float = Field(default=0.0)
    distance_week_start: Optional[date] = Field(default=None)
    distance_synced_at: Optional[datetime] = Field(default=None)

"""Auth and user API schemas. Owned by the accounts feature."""

from __future__ import annotations

from datetime import date

from lfd_account import check_avatar
from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_core import PydanticCustomError


class SkillState(BaseModel):
    id: str
    name: str
    xp: int
    level: int
    next_level_xp: int
    xp_to_next: int
    progress: float


class CareerState(BaseModel):
    xp: int
    level: int
    title: str
    next_level_xp: int
    xp_to_next: int
    progress: float


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    created_at: str
    full_name: str | None = None
    avatar: str
    display_name: str = "Paleontologist"
    specialization: str = "Paleontologist"
    years_of_experience: int = 0
    notable_discovery: str = ""
    favorite_era: str = ""
    xp: int = 0
    level: int = 1
    achievements: list[str] = Field(default_factory=list)
    bio: str = ""
    current_location: str = ""
    is_subscriber: bool = False
    is_admin: bool = False
    total_distance_m: float = 0.0
    weekly_distance_m: float = 0.0
    active_distance_m: float = 0.0
    active_weekly_distance_m: float = 0.0
    distance_week_start: date | None = None
    distance_synced_at: str | None = None

    career_title: str = "Curious Wanderer"
    skills: list[SkillState] = Field(default_factory=list)
    career: CareerState | None = None
    skill_breakdown: dict[str, dict[str, int]] = Field(default_factory=dict)


class UserProfileResponse(UserResponse):
    actual_dinosaurs_count: int = 0
    actual_fossils_count: int = 0
    actual_sites_count: int = 0


class UpdateDistanceRequest(BaseModel):
    total_distance_m: float = Field(..., ge=0)
    weekly_distance_m: float = Field(..., ge=0)
    active_distance_m: float = Field(0, ge=0)
    active_weekly_distance_m: float = Field(0, ge=0)
    week_start: date = Field(..., description="Local Monday (ISO date) for the weekly window")
    # When true, replace same-week weekly counters (heals a bad rollover seed).
    reset_weekly: bool = False


class UpdateSkillXpRequest(BaseModel):
    xp: int = Field(..., ge=0, description="Absolute skill XP to set")


class UserListEntry(BaseModel):
    id: int
    username: str
    display_name: str
    full_name: str | None = None
    avatar: str
    level: int = 1
    actual_dinosaurs_count: int = 0
    actual_fossils_count: int = 0
    actual_sites_count: int = 0


class UserListResponse(BaseModel):
    items: list[UserListEntry]
    total: int
    limit: int
    offset: int
    has_next: bool


class UpdateProfileRequest(BaseModel):
    """Profile fields only: email and password live in Firebase."""

    username: str | None = Field(None, min_length=3, max_length=50)
    full_name: str | None = Field(None, max_length=200)
    avatar: str | None = Field(None, description="One of the shared avatar ids (a01 … a24)")

    @field_validator("avatar")
    @classmethod
    def _known_avatar(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            return check_avatar(value)
        except ValueError as error:
            # A plain ValueError puts the exception object in the 422's ctx, which lfd_api's
            # validation handler cannot serialize (a 500); this error carries only text.
            raise PydanticCustomError("unknown_avatar", str(error)) from None


class FirebaseLoginRequest(BaseModel):
    id_token: str = Field(..., description="Firebase ID token from the client")


class AuthResponse(BaseModel):
    user: UserResponse
    access_token: str
    token_type: str = "bearer"
    message: str


class AvailabilityResponse(BaseModel):
    available: bool



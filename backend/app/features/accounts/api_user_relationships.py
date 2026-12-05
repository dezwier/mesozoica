"""User relationship endpoints (friend requests, friends, blocks): the shared lfd-social router."""

from __future__ import annotations

from lfd_social.fastapi import router as social_router

from app.core.database import get_session
from app.core.security import get_current_user
from app.features.accounts.application.relationships import public_users, relationships

router = social_router(
    relationships, current_user=get_current_user, get_session=get_session, user_out=public_users
)

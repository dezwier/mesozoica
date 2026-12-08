"""POST /analytics/events: the phone's usage events (shared lfd-analytics).

Before sign-in (or with a stale token) the events count under the phone's install id, so the
user dependency never answers 401.
"""

from __future__ import annotations

from fastapi import Depends
from lfd_analytics import events_router

from app.core.analytics import analytics
from app.core.security import get_optional_current_user
from app.features.accounts.models.user import User


def _user_id(user: User | None = Depends(get_optional_current_user)) -> int | None:
    return user.id if user else None


router = events_router(analytics, user_id=_user_id)

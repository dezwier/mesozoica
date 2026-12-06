"""User notifications endpoints: the shared lfd-notifications inbox router. Owned by the accounts feature."""

from __future__ import annotations

from lfd_notifications.inbox import router as inbox_router

from app.core.database import get_session
from app.core.security import get_current_user
from app.features.accounts.application.notification_enrichment import inbox

router = inbox_router(inbox, current_user=get_current_user, get_session=get_session)

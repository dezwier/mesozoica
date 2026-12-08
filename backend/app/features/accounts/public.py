"""Supported cross-feature account and notification surface."""

# Models and contracts first: a module that imports this one mid-cycle still finds them.
from app.features.accounts.application.celebrations import (
    CelebrationNotificationDescriptor,
    create_site_celebration_notification,
    deliver_site_celebration_notification,
)
from app.features.accounts.models.user import (
    User,
)
from app.features.accounts.models.user_notification import (
    UserNotification,
    UserNotificationType,
)
from app.features.accounts.schemas.auth import (
    UserProfileResponse,
)

# accounts.application.users imports progression, whose skills import User from here:
# its names load on first use, so either side may be imported first.
_FROM_USERS = ("delete_user_account", "user_to_profile_response")

__all__ = [name for name in globals() if not name.startswith("_")] + list(_FROM_USERS)


def __getattr__(name: str):
    if name in _FROM_USERS:
        from app.features.accounts.application import users

        return getattr(users, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

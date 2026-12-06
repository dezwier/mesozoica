"""HTTP adapters owned by the accounts feature."""

from app.core.database import get_session
from app.core.security import get_current_user
from app.features.accounts.api_account import router as account_router
from app.features.accounts.api_auth_login import router as auth_login_router
from app.features.accounts.api_auth_profile import router as auth_profile_router
from app.features.accounts.api_notifications import router as notifications_router
from app.features.accounts.api_user_relationships import router as relationships_router
from app.features.accounts.api_users import router as users_router
from app.features.accounts.infrastructure.push import device_tokens

# POST /auth/device-token (shared lfd-notifications)
device_token_router = device_tokens.router(
    current_user=get_current_user, get_session=get_session, path="/auth/device-token"
)

routers = (
    auth_login_router,
    auth_profile_router,
    device_token_router,
    account_router,
    users_router,
    relationships_router,
    notifications_router,
)

__all__ = ["routers"]

"""HTTP adapters owned by the accounts feature."""

from lfd_account import account_router, username_router

from app.core.database import get_session
from app.core.security import get_current_user
from app.features.accounts.api_auth_login import router as auth_login_router
from app.features.accounts.api_auth_profile import router as auth_profile_router
from app.features.accounts.api_notifications import router as notifications_router
from app.features.accounts.api_user_relationships import router as relationships_router
from app.features.accounts.api_users import router as users_router
from app.features.accounts.application.users import delete_user_account, delete_user_data
from app.features.accounts.infrastructure.push import device_tokens
from app.features.accounts.models.user import User
from app.features.accounts.schemas.auth import AvailabilityResponse

# POST /auth/device-token (shared lfd-notifications)
device_token_router = device_tokens.router(
    current_user=get_current_user, get_session=get_session, path="/auth/device-token"
)

# DELETE /account/data and DELETE /account (shared lfd-account)
account_router = account_router(
    current_user=get_current_user,
    get_session=get_session,
    delete_data=delete_user_data,
    delete_account=delete_user_account,
    data_description="Delete all progress; keep the account, profile and friends.",
)
# GET /auth/check-username (shared lfd-account)
username_router = username_router(
    model=User, current_user=get_current_user, get_session=get_session, response_model=AvailabilityResponse
)

routers = (
    auth_login_router,
    auth_profile_router,
    username_router,
    device_token_router,
    account_router,
    users_router,
    relationships_router,
    notifications_router,
)

__all__ = ["routers"]

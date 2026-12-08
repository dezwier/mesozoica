"""The app's JWT and the signed-in user (shared lfd-account ``AppTokens`` and ``UserAuth``)."""

from lfd_account import AppTokens, UserAuth

from app.core.config import settings
from app.core.database import get_session
from app.features.accounts.models.user import User

tokens = AppTokens(settings)
create_access_token = tokens.create
verify_token = tokens.verify

# Mesozoica's answers: 403 without a token (the API's established contract), no WWW-Authenticate.
_auth = UserAuth(
    tokens,
    User,
    get_session,
    missing=(403, "Not authenticated"),
    invalid_detail="Invalid or expired token",
    payload_detail="Invalid token payload",
    www_authenticate=False,
    admin_detail="Admin access required",
)
get_current_user = _auth.current_user
get_optional_current_user = _auth.optional_user
get_current_admin_user = _auth.admin_user

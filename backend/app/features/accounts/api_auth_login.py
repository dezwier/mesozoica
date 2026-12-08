"""Sign-in: POST /auth/firebase trades a Firebase ID token for an app session.

The route and its rules are the shared lfd-account (learnfromdata shared/account/SPEC.md);
Mesozoica only says how a new user starts and what the response holds.
"""

from lfd_account import Claims, firebase_router, unique_username
from sqlmodel import Session

from app.core.analytics import analytics
from app.core.database import get_session
from app.core.security import create_access_token
from app.features.accounts.application.users import user_to_response
from app.features.accounts.models.user import User
from app.features.accounts.schemas.auth import AuthResponse, FirebaseLoginRequest


def _create(session: Session, claims: Claims, body: FirebaseLoginRequest) -> User:
    return User(
        username=unique_username(session, User, claims.email, numbered=100),
        email=claims.email or f"firebase_{claims.uid}@placeholder.local",
        firebase_uid=claims.uid,
        full_name=claims.name,
        display_name=claims.name or (claims.email.split("@")[0] if claims.email else "Paleontologist"),
        image_url=claims.picture,
    )


def _respond(session: Session, user: User) -> AuthResponse:
    return AuthResponse(
        user=user_to_response(user),
        access_token=create_access_token(data={"sub": str(user.id)}),
        message="Login successful",
    )


def _after_create(session: Session, user: User) -> None:
    analytics.track(user.id, "signed_up")


router = firebase_router(
    model=User,
    get_session=get_session,
    body_model=FirebaseLoginRequest,
    create=_create,
    respond=_respond,
    response_model=AuthResponse,
    after_create=_after_create,
)

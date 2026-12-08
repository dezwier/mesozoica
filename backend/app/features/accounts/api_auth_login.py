"""Sign-in: POST /auth/firebase trades a Firebase ID token for an app session.

The route and its rules are the shared lfd-account (learnfromdata shared/account/SPEC.md);
Mesozoica only says how a new user starts and what the response holds.
"""

import uuid

from lfd_account import Claims, firebase_router
from sqlmodel import Session, select

from app.core.analytics import analytics
from app.core.database import get_session
from app.core.security import create_access_token
from app.features.accounts.application.users import user_to_response
from app.models.user import User
from app.schemas.auth import AuthResponse, FirebaseLoginRequest


def _unique_username(session: Session, email: str | None) -> str:
    base = ((email or "").split("@")[0].replace(".", "_")[:30]) or "user"
    username, n = base, 0
    while session.exec(select(User).where(User.username == username)).first():
        n += 1
        username = f"{base}{n}" if n < 100 else f"{base}_{uuid.uuid4().hex[:8]}"
    return username


def _create(session: Session, claims: Claims, body: FirebaseLoginRequest) -> User:
    return User(
        username=_unique_username(session, claims.email),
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

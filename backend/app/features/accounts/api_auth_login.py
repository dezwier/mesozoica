"""Sign-in: trade a Firebase ID token for an app session. Owned by the accounts feature.

Contract: learnfromdata shared/account/SPEC.md.
"""

import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlmodel import Session, select

from app.core.database import get_session
from app.core.security import create_access_token
from app.models.user import User
from app.schemas.auth import AuthResponse, FirebaseLoginRequest
from app.features.accounts.application.users import user_to_response
from app.features.accounts.infrastructure.firebase_auth import verify_firebase_id_token

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])

_EMAIL_IN_USE = {
    "code": "email_in_use",
    "message": "This email already belongs to another account. Sign in with that account instead.",
}


def _user_by_email(session: Session, email: str) -> User | None:
    return session.exec(select(User).where(func.lower(User.email) == email)).first()


def _unique_username(session: Session, email: str | None) -> str:
    base = ((email or "").split("@")[0].replace(".", "_")[:30]) or "user"
    username, n = base, 0
    while session.exec(select(User).where(User.username == username)).first():
        n += 1
        username = f"{base}{n}" if n < 100 else f"{base}_{uuid.uuid4().hex[:8]}"
    return username


def _sync_verified_email(session: Session, user: User, email: str | None, verified: bool) -> None:
    """A verified Firebase email is the account email: this is how email changes arrive."""
    if not email or not verified or (user.email or "").lower() == email:
        return
    owner = _user_by_email(session, email)
    if owner is not None and owner.id != user.id:
        logger.warning("Verified email of user %s is taken by user %s; not synced", user.id, owner.id)
        return
    user.email = email


@router.post("/firebase", response_model=AuthResponse)
async def login_firebase(
    body: FirebaseLoginRequest,
    session: Session = Depends(get_session),
):
    """Find the user by Firebase uid, creating it if new, and return an app session."""
    try:
        claims = verify_firebase_id_token(body.id_token)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(error)) from error

    uid = claims["uid"]
    email = claims.get("email")
    verified = claims.get("email_verified", False)

    user = session.exec(select(User).where(User.firebase_uid == uid)).first()
    if user is None and email:
        existing = _user_by_email(session, email)
        if existing is not None:
            # A user from before Firebase (no uid yet) is claimed when the
            # token proves the email; any other clash is a different account.
            if existing.firebase_uid is not None or not verified:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=_EMAIL_IN_USE)
            existing.firebase_uid = uid
            user = existing

    if user is None:
        name = claims.get("name")
        user = User(
            username=_unique_username(session, email),
            email=email or f"firebase_{uid}@placeholder.local",
            firebase_uid=uid,
            full_name=name,
            display_name=name or (email.split("@")[0] if email else "Paleontologist"),
            image_url=claims.get("picture"),
        )
    else:
        _sync_verified_email(session, user, email, verified)

    session.add(user)
    session.commit()
    session.refresh(user)
    return AuthResponse(
        user=user_to_response(user),
        access_token=create_access_token(data={"sub": str(user.id)}),
        message="Login successful",
    )

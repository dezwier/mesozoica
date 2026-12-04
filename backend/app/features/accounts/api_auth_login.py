"""Sign-in: trade a Firebase ID token for an app session. Owned by the accounts feature.

Contract: learnfromdata shared/account/SPEC.md; the rules come from the shared
lfd-account package.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from lfd_account import EMAIL_IN_USE, Claims, EmailInUse, InvalidToken, sign_in, verify_id_token
from sqlalchemy import func
from sqlmodel import Session, select

from app.core.database import get_session
from app.core.security import create_access_token
from app.models.user import User
from app.schemas.auth import AuthResponse, FirebaseLoginRequest
from app.features.accounts.application.users import user_to_response

router = APIRouter(prefix="/auth", tags=["auth"])


def _unique_username(session: Session, email: str | None) -> str:
    base = ((email or "").split("@")[0].replace(".", "_")[:30]) or "user"
    username, n = base, 0
    while session.exec(select(User).where(User.username == username)).first():
        n += 1
        username = f"{base}{n}" if n < 100 else f"{base}_{uuid.uuid4().hex[:8]}"
    return username


@router.post("/firebase", response_model=AuthResponse)
async def login_firebase(
    body: FirebaseLoginRequest,
    session: Session = Depends(get_session),
):
    """Find the user by Firebase uid, creating it if new, and return an app session."""
    try:
        claims = verify_id_token(body.id_token)
    except InvalidToken as error:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(error)) from error

    def create(c: Claims) -> User:
        return User(
            username=_unique_username(session, c.email),
            email=c.email or f"firebase_{c.uid}@placeholder.local",
            firebase_uid=c.uid,
            full_name=c.name,
            display_name=c.name or (c.email.split("@")[0] if c.email else "Paleontologist"),
            image_url=c.picture,
        )

    try:
        user = sign_in(
            claims,
            by_uid=lambda uid: session.exec(select(User).where(User.firebase_uid == uid)).first(),
            by_email=lambda email: session.exec(
                select(User).where(func.lower(User.email) == email)
            ).first(),
            create=create,
        ).user
    except EmailInUse:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=EMAIL_IN_USE)

    session.add(user)
    session.commit()
    session.refresh(user)
    return AuthResponse(
        user=user_to_response(user),
        access_token=create_access_token(data={"sub": str(user.id)}),
        message="Login successful",
    )

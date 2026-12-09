"""Auth profile endpoints. Owned by the accounts feature."""


from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.database import get_session
from app.core.security import get_current_user
from app.features.accounts.application.users import user_to_response
from app.features.accounts.models.user import User
from app.features.accounts.schemas.auth import (
    AuthResponse,
    UpdateProfileRequest,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.patch("/update-profile", response_model=AuthResponse)
async def update_profile(
    update_data: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    user = current_user
    if update_data.username is not None and update_data.username != user.username:
        existing = session.exec(
            select(User).where(User.username == update_data.username)
        ).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already exists",
            )
        user.username = update_data.username

    if update_data.full_name is not None:
        user.full_name = update_data.full_name
        if not user.display_name or user.display_name == user.username:
            user.display_name = update_data.full_name

    if update_data.avatar is not None:
        user.avatar = update_data.avatar  # a known id: UpdateProfileRequest checks it (422 otherwise)

    session.add(user)
    session.commit()
    session.refresh(user)
    return AuthResponse(
        user=user_to_response(user),
        access_token="",
        message="Profile updated successfully",
    )

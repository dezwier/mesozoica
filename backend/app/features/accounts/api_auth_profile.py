"""Auth profile endpoints. Owned by the accounts feature."""


from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlmodel import Session, select

from app.core.database import get_session
from app.core.security import get_current_user
from app.features.accounts.application.user_images import (
    delete_user_image_file,
    profile_webp,
    save_user_image,
    user_image_name,
    user_image_url,
)
from app.features.accounts.application.users import user_to_response
from app.features.accounts.models.user import User
from app.features.accounts.schemas.auth import (
    AuthResponse,
    UpdateProfileRequest,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/upload-profile-image", response_model=AuthResponse)
async def upload_profile_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    try:
        file_content = await file.read()
        try:
            image_bytes = profile_webp(file_content)
        except ValueError as error:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error
        name = user_image_name(current_user.id)
        save_user_image(name, image_bytes)
        image_url = user_image_url(name)
        if current_user.image_url and current_user.image_url != image_url:
            delete_user_image_file(current_user.image_url)
        current_user.image_url = image_url
        session.add(current_user)
        session.commit()
        session.refresh(current_user)
        return AuthResponse(
            user=user_to_response(current_user),
            access_token="",
            message="Profile image uploaded successfully",
        )
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to upload profile image: {error}",
        ) from error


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

    session.add(user)
    session.commit()
    session.refresh(user)
    return AuthResponse(
        user=user_to_response(user),
        access_token="",
        message="Profile updated successfully",
    )

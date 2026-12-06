"""Account lifecycle (learnfromdata shared/account/SPEC.md). Owned by the accounts feature."""

from fastapi import APIRouter, Depends, status
from sqlmodel import Session

from app.core.database import get_session
from app.core.security import get_current_user
from app.features.accounts.application.users import delete_user_account, delete_user_data
from app.models.user import User

router = APIRouter(prefix="/account", tags=["account"])


@router.delete("/data", status_code=status.HTTP_204_NO_CONTENT)
async def delete_data(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Delete all progress; keep the account, profile and friends."""
    delete_user_data(session, current_user)
    return None


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Delete the account, its data and the Firebase user."""
    delete_user_account(session, current_user)
    return None

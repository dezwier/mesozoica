"""Friends and blocks on the shared lfd-social (learnfromdata/shared/social/SPEC.md)."""

from __future__ import annotations

from datetime import datetime, timezone

from lfd_social import REQUEST_ACCEPTED, REQUEST_RECEIVED, Relationships
from sqlmodel import Session

from app.features.accounts.models.user import User
from app.features.accounts.models.user_notification import UserNotification, UserNotificationType
from app.features.accounts.models.user_user import UserUser

_EVENTS = {
    REQUEST_RECEIVED: UserNotificationType.FRIEND_REQUEST_RECEIVED,
    REQUEST_ACCEPTED: UserNotificationType.FRIEND_REQUEST_ACCEPTED,
}


def _notify(session: Session, recipient: User, actor_id: int, event: str) -> None:
    session.add(UserNotification(user_id=recipient.id, type=_EVENTS[event], actor_user_id=actor_id))


def public_users(_session: Session, users: list[User]) -> list:
    from app.features.accounts.application.users import user_to_response

    return [user_to_response(u) for u in users]


relationships = Relationships(
    UserUser, User, notify=_notify, now=lambda: datetime.now(timezone.utc)
)

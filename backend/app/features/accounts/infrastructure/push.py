"""
Mesozoica's push notifications: what to send and to whom. Device tokens and FCM are the
shared lfd-push (learnfromdata/shared/push); nothing is sent when Firebase is not configured.
"""

from __future__ import annotations

from lfd_push import DeviceTokens
from sqlmodel import Session, select

from app.features.accounts.models.user_device_token import UserDeviceToken

device_tokens = DeviceTokens(UserDeviceToken)


def _get_unread_notification_badge_count(session: Session, user_id: int) -> int:
    from app.models.user_notification import UserNotification

    rows = session.exec(
        select(UserNotification.id)
        .where(UserNotification.user_id == user_id)
        .where(UserNotification.read == False)  # noqa: E712
    ).all()
    return len(rows)


def sync_unread_badge(session: Session, user_id: int) -> None:
    """Push the current unread notification count to the device app-icon badge."""
    if device_tokens.for_user(session, user_id):
        device_tokens.sync_badge(session, user_id, _get_unread_notification_badge_count(session, user_id))


def send_site_celebration_push(
    session: Session,
    *,
    user_id: int,
    site_id: int,
    notification_id: int,
    notification_type: str,
    site_label: str,
) -> None:
    """Send the standard FCM payload for a site celebration."""
    from app.features.accounts.models.user_notification import UserNotificationType

    labels = {
        UserNotificationType.SITE_DISCOVERED: "discovered",
        UserNotificationType.SITE_IDENTIFIED: "identified",
        UserNotificationType.SITE_DOCUMENTED: "documented",
    }
    verb = labels.get(notification_type)
    if verb is None:
        raise ValueError(f"Unsupported site celebration type: {notification_type}")
    if not device_tokens.for_user(session, user_id):
        return
    device_tokens.notify(
        session,
        user_id,
        title="Mesozoica",
        body=f"Site {verb}: {site_label}",
        data={
            "type": notification_type,
            "site_id": str(site_id),
            "notification_id": str(notification_id),
        },
        badge=_get_unread_notification_badge_count(session, user_id),
    )

"""
Mesozoica's push notifications: what to send and to whom. Device tokens and FCM are the
shared lfd-notifications (learnfromdata/shared/notifications); nothing is sent when Firebase is not configured.
"""

from __future__ import annotations

from lfd_notifications import DeviceTokens
from sqlmodel import Session

from app.features.accounts.models.user_device_token import UserDeviceToken

device_tokens = DeviceTokens(UserDeviceToken)


def _badge(session: Session, user_id: int) -> int:
    """The app icon badge: every unread notification (lfd-notifications ``Inbox.badge_count``)."""
    from app.features.accounts.application.notification_enrichment import inbox

    return inbox.badge_count(session, user_id)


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
        badge=_badge(session, user_id),
    )

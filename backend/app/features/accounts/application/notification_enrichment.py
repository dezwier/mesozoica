"""The in-app inbox on the shared lfd-notifications (learnfromdata/shared/notifications/SPEC.md).

Mesozoica adds the site to each item.
"""

from __future__ import annotations

from lfd_notifications import Inbox
from sqlmodel import Session, select

from app.features.accounts.infrastructure.push import device_tokens
from app.features.accounts.models.user import User
from app.features.accounts.models.user_notification import UserNotification
from app.features.sites.public import Site


def describe(session: Session, rows: list) -> list[dict]:
    """Site id and title per notification."""
    from app.features.sites.public import site_display_title

    ids = {n.site_id for n in rows if n.site_id is not None}
    sites = {s.site_id: s for s in session.exec(select(Site).where(Site.site_id.in_(ids))).all()} if ids else {}
    return [{"site_id": n.site_id, "site_label": site_display_title(sites.get(n.site_id))} for n in rows]


inbox = Inbox(UserNotification, User, describe=describe, tokens=device_tokens)

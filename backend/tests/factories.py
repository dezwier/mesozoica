"""Shared test factories: users, auth headers, tool types, owned tools and field sites.

Each factory commits and refreshes what it creates. Test modules that want
their own defaults bind them with ``functools.partial``.
"""

from __future__ import annotations

from decimal import Decimal

from sqlmodel import Session, col, select

from app.core.security import create_access_token
from app.features.accounts.models.user import User
from app.features.sites.models.site import Site
from app.features.sites.models.site_type import SiteType
from app.features.tools.models.tool import Tool
from app.features.tools.models.tool_type import ToolType
from app.features.tools.models.user_tool import USER_TOOL_ACTION_OWNED, UserTool
from app.shared.data_sources import DATA_SOURCE_FIELD


def _save(session: Session, row):
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def auth_headers(user: User | int) -> dict[str, str]:
    """Bearer header for ``user`` (a User or a user id)."""
    user_id = user if isinstance(user, int) else user.id
    return {"Authorization": f"Bearer {create_access_token({'sub': str(user_id)})}"}


def make_user(
    session: Session,
    *,
    username: str = "player",
    email: str | None = None,
    is_admin: bool = False,
) -> User:
    return _save(
        session,
        User(
            username=username,
            email=email or f"{username}@example.com",
            password="x",
            is_admin=is_admin,
        ),
    )


def user_with_headers(
    session: Session,
    *,
    username: str,
    email: str | None = None,
    is_admin: bool = False,
) -> tuple[User, dict[str, str]]:
    user = make_user(session, username=username, email=email, is_admin=is_admin)
    return user, auth_headers(user)


def headers_for(session: Session, *, username: str, is_admin: bool = False) -> dict[str, str]:
    """Create a user and return only its auth headers."""
    return user_with_headers(session, username=username, is_admin=is_admin)[1]


def make_tool_type(
    session: Session,
    *,
    name: str,
    scientific_tool: str,
    action: str,
    category: str = "1 field_survey",
    rarity: int = 1,
) -> ToolType:
    return _save(
        session,
        ToolType(
            name=name,
            category=category,
            scientific_tool=scientific_tool,
            description="test",
            rarity=rarity,
            action=action,
        ),
    )


def grant_tool(
    session: Session,
    *,
    user_id: int,
    tool_id: int,
    level: int = 1,
    params_json: dict | None = None,
) -> Tool:
    """Give ``user_id`` an owned instance of catalog tool type ``tool_id``."""
    instance = Tool(tool_type_id=tool_id, level=level, params_json=params_json)
    session.add(instance)
    session.flush()
    session.add(
        UserTool(
            user_id=user_id,
            tool_id=int(instance.id),
            action=USER_TOOL_ACTION_OWNED,
        )
    )
    return _save(session, instance)


def _site_type(session: Session, *, any_type: bool = False) -> SiteType:
    query = select(SiteType)
    if not any_type:
        query = query.where(
            col(SiteType.period) == "cretaceous",
            col(SiteType.rock_type) == "sandstone",
        )
    site_type = session.exec(query).first()
    if site_type is None:
        site_type = _save(session, SiteType(period="cretaceous", rock_type="sandstone"))
    return site_type


def make_site(
    session: Session,
    *,
    site_id: int,
    lat: float = 50.0,
    lon: float = 4.0,
) -> Site:
    """A cretaceous sandstone field site at (lat, lon), typed with any existing site type."""
    return _save(
        session,
        Site(
            site_id=site_id,
            latitude=Decimal(str(lat)),
            longitude=Decimal(str(lon)),
            rock_type="sandstone",
            period="cretaceous",
            site_type_id=_site_type(session, any_type=True).id,
            data_source=DATA_SOURCE_FIELD,
        ),
    )


def seed_field_site(session: Session, *, site_id: int) -> Site:
    """A Montana cretaceous sandstone field site with fixed discovery odds."""
    return _save(
        session,
        Site(
            site_id=site_id,
            latitude=Decimal("40.000000"),
            longitude=Decimal("-100.000000"),
            country_code="US",
            state="Montana",
            rock_type="sandstone",
            period="cretaceous",
            site_type_id=_site_type(session).id,
            data_source=DATA_SOURCE_FIELD,
            odd_dino_count=0.7,
            odd_fossil_count=0.5,
            odd_completeness=0.5,
            odd_quality=0.5,
            odd_depth=0.3,
        ),
    )

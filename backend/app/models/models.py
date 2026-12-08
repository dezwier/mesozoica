"""
Barrel re-export for SQLModel tables.

Alembic imports this module to detect schema changes.
"""

from app.features.specimens.models.dinosaur import Dinosaur
from app.features.specimens.models.dinosaur_type import DinosaurType
from app.features.specimens.models.fossil import Fossil
from app.features.game_config.models_release import GameConfigRelease
from app.features.game_config.models_revision import GameConfigRevision
from app.features.sites.models.site import Site
from app.features.sites.models.site_type import SiteType
from app.features.tools.models.tool import Tool
from app.features.tools.models.tool_session import ToolSession
from app.features.tools.models.tool_session_event import ToolSessionEvent
from app.features.tools.models.tool_type import ToolType
from app.features.accounts.models.user import User
from app.features.accounts.models.user_device_token import UserDeviceToken
from app.features.specimens.models.user_dinosaur import UserDinosaur
from app.features.specimens.models.user_fossil import UserFossil
from app.features.accounts.models.user_notification import UserNotification
from app.features.sites.models.user_site import UserSite
from app.features.tools.models.user_tool import UserTool
from app.features.accounts.models.user_user import UserUser
from app.features.weather.models import Weather

__all__ = [
    "Dinosaur",
    "DinosaurType",
    "Fossil",
    "GameConfigRelease",
    "GameConfigRevision",
    "Site",
    "SiteType",
    "Tool",
    "ToolSession",
    "ToolSessionEvent",
    "ToolType",
    "User",
    "UserDeviceToken",
    "UserDinosaur",
    "UserFossil",
    "UserNotification",
    "UserSite",
    "UserTool",
    "UserUser",
    "Weather",
]

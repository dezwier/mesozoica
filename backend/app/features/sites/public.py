"""Supported cross-feature surface for excavation sites."""

import importlib

# Models and contracts first: a module that imports this one mid-cycle still finds them.
from app.features.sites.models.site import (
    HOW_DISCOVERED_AERIAL_RECON,
    HOW_DISCOVERED_VALUES,
    Site,
)
from app.features.sites.models.site_type import SiteType
from app.features.sites.models.user_site import (
    SITE_STATUS_DISCOVERED,
    SITE_STATUS_EXHAUSTED,
    SITE_STATUS_HIDDEN,
    STATUS_ROLES,
    USER_SITE_ROLE_DISCOVERER,
    USER_SITE_ROLE_DISGUISER,
    UserSite,
    role_to_status,
)
from app.features.sites.schemas.site import (
    SiteExplorationUpdateRequest,
    SiteSummary,
)
from app.shared.geography.constants import FIELD_SITE_ID_START
from app.shared.geography.geo_utils import haversine_km
from app.shared.geography.survey_grid import (
    cell_indices,
    cell_latlon_bbox,
    cell_meter_bounds,
    meters_to_latlon,
    snap_to_cell_center,
)

# Application names load on first use: application code across features imports the
# models above from here, so importing it eagerly would close import cycles.
_LAZY = {
    "apply_site_exploration_update": ("app.features.sites.application.exploration", "apply_site_exploration_update"),
    "get_site_by_id": ("app.features.sites.application.list", "get_site_by_id"),
    "count_sites_in_cell": ("app.features.sites.application.nearby", "count_sites_in_cell"),
    "list_sites_in_cell": ("app.features.sites.application.nearby", "list_sites_in_cell"),
    "lookup_country_state": ("app.features.sites.application.reverse_geocode", "lookup_country_state"),
    "effective_site_type": ("app.features.sites.application.site_type_fallback", "effective_site_type"),
    "load_site_types_by_period": ("app.features.sites.application.site_type_fallback", "load_site_types_by_period"),
    "site_type_sync_exit_code": ("app.features.sites.application.site_type_sync", "site_type_sync_exit_code"),
    "sync_site_types": ("app.features.sites.application.site_type_sync", "sync_site_types"),
    "latest_user_site_join_condition": ("app.features.sites.application.status_join", "latest_user_site_join_condition"),
    "latest_user_site_subquery": ("app.features.sites.application.status_join", "latest_user_site_subquery"),
    "SiteRow": ("app.features.sites.application.summary", "SiteRow"),
    "site_sync_exit_code": ("app.features.sites.application.sync", "site_sync_exit_code"),
    "sync_sites": ("app.features.sites.application.sync", "sync_sites"),
    "site_display_title": ("app.features.sites.domain.labels", "site_display_title"),
}


def __getattr__(name: str):
    if name not in _LAZY:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module, attr = _LAZY[name]
    return getattr(importlib.import_module(module), attr)


__all__ = [name for name in globals() if not name.startswith("_") and name != "importlib"] + list(_LAZY)

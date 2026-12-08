"""Supported cross-feature surface for procedural field sites."""

import importlib

# Application names load on first use: application code across features imports the
# models above from here, so importing it eagerly would close import cycles.
_LAZY = {
    "FIELD_SITE_ID_START": ("app.features.field.application", "FIELD_SITE_ID_START"),
    "FieldSiteLazyConfig": ("app.features.field.application", "FieldSiteLazyConfig"),
    "cell_key": ("app.features.field.application", "cell_key"),
    "get_field_ensure_job": ("app.features.field.application", "get_field_ensure_job"),
    "get_survey_job": ("app.features.field.application", "get_survey_job"),
    "log_field_event": ("app.features.field.application", "log_field_event"),
    "normalize_reason": ("app.features.field.application", "normalize_reason"),
    "purge_all_field_data": ("app.features.field.application", "purge_all_field_data"),
    "schedule_field_site_ensure": ("app.features.field.application", "schedule_field_site_ensure"),
    "apply_site_discovery_enrichment": ("app.features.field.application.field_coordinate_enrich", "apply_site_discovery_enrichment"),
    "STATUS_PENDING": ("app.features.field.application.field_ensure_queue", "STATUS_PENDING"),
    "STATUS_RUNNING": ("app.features.field.application.field_ensure_queue", "STATUS_RUNNING"),
    "enqueue_field_site_ensure": ("app.features.field.application.field_ensure_queue", "enqueue_field_site_ensure"),
    "DiscoverFossilOnboardResult": ("app.features.field.application.field_fossil_onboard", "DiscoverFossilOnboardResult"),
    "ensure_fossils_on_site_discovery": ("app.features.field.application.field_fossil_onboard", "ensure_fossils_on_site_discovery"),
    "surface_fossil_summaries": ("app.features.field.application.field_fossil_onboard", "surface_fossil_summaries"),
    "field_job_queue": ("app.features.field.application.field_jobs", "queue"),
}


def __getattr__(name: str):
    if name not in _LAZY:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module, attr = _LAZY[name]
    return getattr(importlib.import_module(module), attr)


__all__ = [name for name in globals() if not name.startswith("_") and name != "importlib"] + list(_LAZY)

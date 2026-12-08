"""Tool parameter defaults and effective per-instance values."""

from __future__ import annotations

from typing import Any

from app.features.game_config.public import get_game_config
from app.features.tools.models.tool import Tool
from app.features.tools.models.tool_type import ToolType

_EMPTY: dict[str, Any] = {}


def yaml_defaults_for_tool_type(tool_type: ToolType) -> dict[str, Any]:
    cfg = get_game_config().tool_actions
    by_name = {
        "Aerial Recon": cfg.aerial_recon.model_dump(mode="json"),
        "Aerial Scout": cfg.aerial_scout.model_dump(mode="json"),
        "Geo Compass": cfg.geo_compass.model_dump(mode="json"),
        "Proximity Scanner": cfg.proximity_scanner.model_dump(mode="json"),
        "Site Navigator": cfg.site_navigator.model_dump(mode="json"),
        "Orbit Survey": cfg.orbit_survey.model_dump(mode="json"),
        "Formation Map": cfg.formation_map.model_dump(mode="json"),
        "Terrain Echo": cfg.terrain_echo.model_dump(mode="json"),
        "Ridge Glass": cfg.ridge_glass.model_dump(mode="json"),
        "Trail Striders": cfg.trail_striders.model_dump(mode="json"),
        "Expedition Drivetrain": cfg.expedition_drivetrain.model_dump(mode="json"),
        "Canyon Throttle": cfg.canyon_throttle.model_dump(mode="json"),
        "Overland Chassis": cfg.overland_chassis.model_dump(mode="json"),
        "Nocturne Lens": cfg.nocturne_lens.model_dump(mode="json"),
        "Brush Scrim": cfg.brush_scrim.model_dump(mode="json"),
        "Blackout Cover": cfg.blackout_cover.model_dump(mode="json"),
    }
    payload = by_name.get(tool_type.name, _EMPTY)
    return dict(payload)


def base_params_for_tool_type(tool_type: ToolType) -> dict[str, Any]:
    # YAML is the schema/default source; DB overrides win for overlapping keys
    # so newly added knobs still appear when default_params_json is stale.
    payload = yaml_defaults_for_tool_type(tool_type)
    configured = tool_type.default_params_json or {}
    if configured:
        payload.update(configured)
    return payload


def effective_params_for_instance(tool_type: ToolType, instance: Tool) -> dict[str, Any]:
    payload = base_params_for_tool_type(tool_type)
    payload.update(instance.params_json or {})
    return payload

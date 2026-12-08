"""Tests for Ridge Glass timed sessions and global discovery buffs."""

from __future__ import annotations

from datetime import datetime, timedelta
from functools import partial

import pytest
from sqlmodel import Session, select

from app.core.exceptions import ValidationError
from app.features.game_config.domain import ParamModifier, get_game_config
from app.features.progression.application.main_params import resolve_site_discovery_main_params
from app.features.sites.domain.discovery_params import resolve_site_discovery_params
from app.features.tools.application.actions.tool_session import (
    get_active_timed_session,
    start_timed_session,
)
from app.features.tools.models.tool_session import (
    ACTION_KEY_EXPEDITION_DRIVETRAIN,
    ACTION_KEY_ORBIT_SURVEY,
    ACTION_KEY_RIDGE_GLASS,
    SESSION_STATUS_ACTIVE,
    SESSION_STATUS_CANCELLED,
    SESSION_STATUS_COMPLETED,
    ToolSession,
)
from app.features.weather.domain_solar import period_at
from app.features.weather.infrastructure.service import WeatherSnapshot, cell_for
from tests.factories import (
    auth_headers,
    grant_tool,
    make_site,
    make_tool_type,
    make_user,
)

_user = partial(make_user, username="ridge")
_tool = partial(make_tool_type, category="2 bone_quarry", scientific_tool="binoculars", action="Scout")


def _stub_overcast_weather(monkeypatch: pytest.MonkeyPatch) -> None:
    """Avoid live Open-Meteo; overcast is identity for discovery multipliers."""

    def _fake(*, lat: float, lon: float) -> WeatherSnapshot:
        return WeatherSnapshot(
            weather_type="overcast",
            temperature_c=15.0,
            weather_time=period_at(latitude=lat, longitude=lon),
            observed_at=datetime.now(),
            cell=cell_for(lat, lon),
            wmo_code=3,
        )

    monkeypatch.setattr("app.features.weather.infrastructure.service.get_weather", _fake)


def test_tool_actions_yaml_loads_ridge_glass_knobs() -> None:
    get_game_config.cache_clear()
    cfg = get_game_config().tool_actions.ridge_glass
    assert cfg.duration_minutes == 60
    vis = cfg.site_discovery_mod("visibility_distance_m")
    chance = cfg.site_discovery_mod("discovery_chance")
    speed = cfg.site_discovery_mod("discovery_max_speed_kmh")
    assert vis == ParamModifier(op="multiply", value=1.3)
    assert chance == ParamModifier(op="multiply", value=1.3)
    assert speed == ParamModifier(op="multiply", value=0.7)
    assert cfg.added_visibility_range_m is None  # multiply, not add
    assert cfg.added_discovery_rate is None
    mods = cfg.modifies_main_params
    assert mods is not None
    assert "visibility_distance_m" in mods.params_for("using", "field_survey")
    assert "discovery_chance" in mods.params_for("using", "field_survey")
    assert "discovery_max_speed_kmh" in mods.params_for("using", "field_survey")


def test_start_ridge_glass_session_snapshots_and_replaces(
    client, session: Session
) -> None:
    user = _user(session)
    ridge = _tool(session, name="Ridge Glass")
    grant_tool(session, user_id=int(user.id), tool_id=int(ridge.id))
    headers = auth_headers(user)

    first = client.post(
        f"/api/v1/tools/{ridge.id}/sessions",
        headers=headers,
    )
    assert first.status_code in (201, 202), first.text
    body = first.json()
    assert body["action_key"] == ACTION_KEY_RIDGE_GLASS
    assert body["status"] == SESSION_STATUS_ACTIVE
    assert body["params"]["duration_minutes"] == 60
    mods = body["params"]["modifies_main_params"]["using"]["field_survey"]
    assert mods["visibility_distance_m"] == {"op": "multiply", "value": 1.3}
    assert mods["discovery_chance"] == {"op": "multiply", "value": 1.3}

    second = client.post(
        f"/api/v1/tools/{ridge.id}/sessions",
        headers=headers,
    )
    assert second.status_code == 400
    assert "Ridge Glass is already in use" in second.json()["detail"]
    rows = session.exec(select(ToolSession)).all()
    assert len(rows) == 1
    assert rows[0].status == SESSION_STATUS_ACTIVE


def test_cancel_and_restore_ridge_glass(client, session: Session) -> None:
    user = _user(session)
    ridge = _tool(session, name="Ridge Glass")
    grant_tool(session, user_id=int(user.id), tool_id=int(ridge.id))
    headers = auth_headers(user)

    started = client.post(
        f"/api/v1/tools/{ridge.id}/sessions",
        headers=headers,
    )
    assert started.status_code in (201, 202)
    session_id = started.json()["session_id"]

    active = client.get(
        "/api/v1/tools/sessions/active",
        headers=headers,
        params={"action_key": ACTION_KEY_RIDGE_GLASS},
    )
    assert active.status_code == 200
    assert len(active.json()["items"]) == 1

    cancelled = client.post(
        f"/api/v1/tools/sessions/{session_id}/cancel",
        headers=headers,
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == SESSION_STATUS_CANCELLED

    missing = client.get(
        "/api/v1/tools/sessions/active",
        headers=headers,
        params={"action_key": ACTION_KEY_RIDGE_GLASS},
    )
    assert missing.status_code == 200
    assert missing.json()["items"] == []


def test_ridge_glass_boosts_all_sites_globally(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    get_game_config.cache_clear()
    _stub_overcast_weather(monkeypatch)
    user = _user(session, username="boost")
    ridge = _tool(session, name="Ridge Glass")
    grant_tool(session, user_id=int(user.id), tool_id=int(ridge.id))

    near = make_site(session, site_id=93001, lat=40.0, lon=-100.0)
    far = make_site(session, site_id=93002, lat=40.01, lon=-100.0)

    start_timed_session(session, user_id=int(user.id), tool_id=int(ridge.id))
    weather_time = period_at(latitude=40.0, longitude=-100.0)
    ridge_cfg = get_game_config().tool_actions.ridge_glass
    assert ridge_cfg.modifies_main_params is not None
    tool_mods = ridge_cfg.modifies_main_params.params_for(
        "using", "field_survey"
    )
    expected = resolve_site_discovery_main_params(
        skill_level=1,
        weather_time=weather_time,
        weather_type="overcast",
        tool_mods=tool_mods,
    )
    expected_visibility = expected["visibility_distance_m"]
    expected_chance = expected["discovery_chance"]

    near_params = resolve_site_discovery_params(
        session,
        user_id=int(user.id),
        site=near,
        lat=40.0,
        lon=-100.0,
    )
    far_params = resolve_site_discovery_params(
        session,
        user_id=int(user.id),
        site=far,
        lat=40.0,
        lon=-100.0,
    )
    assert near_params.visibility_distance_m == expected_visibility
    assert near_params.discovery_chance == expected_chance
    assert far_params.visibility_distance_m == expected_visibility
    assert far_params.discovery_chance == expected_chance


def test_expired_ridge_glass_session_ignored(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    get_game_config.cache_clear()
    _stub_overcast_weather(monkeypatch)
    user = _user(session, username="expired")
    ridge = _tool(session, name="Ridge Glass")
    instance = grant_tool(session, user_id=int(user.id), tool_id=int(ridge.id))
    site = make_site(session, site_id=93021, lat=42.0, lon=-102.0)

    now = datetime.utcnow()
    session.add(
        ToolSession(
            user_id=int(user.id),
            tool_id=int(instance.id),
            action_key=ACTION_KEY_RIDGE_GLASS,
            status=SESSION_STATUS_ACTIVE,
            started_at=now - timedelta(hours=2),
            expires_at=now - timedelta(minutes=5),
            params_json={
                "duration_minutes": 60,
                "modifies_main_params": {
                    "using": {
                        "field_survey": {
                            "visibility_distance_m": {
                                "op": "add",
                                "value": 20.0,
                            },
                            "discovery_chance": {"op": "add", "value": 0.1},
                        }
                    }
                },
            },
            state_json={},
            created_at=now - timedelta(hours=2),
            updated_at=now - timedelta(hours=2),
        )
    )
    session.commit()

    baseline = resolve_site_discovery_main_params(
        skill_level=1,
        weather_time=period_at(latitude=42.0, longitude=-102.0),
        weather_type="overcast",
    )
    params = resolve_site_discovery_params(
        session,
        user_id=int(user.id),
        site=site,
        lat=42.0,
        lon=-102.0,
    )
    assert params.visibility_distance_m == baseline["visibility_distance_m"]
    assert params.discovery_chance == baseline["discovery_chance"]
    assert (
        get_active_timed_session(
            session,
            user_id=int(user.id),
            action_keys=(ACTION_KEY_RIDGE_GLASS,),
        )
        is None
    )
    row = session.exec(select(ToolSession)).one()
    assert row.status == SESSION_STATUS_COMPLETED


def test_rejects_when_orbit_survey_already_in_use(session: Session) -> None:
    user = _user(session)
    ridge = _tool(session, name="Ridge Glass")
    orbit = _tool(session, name="Orbit Survey", action="Scan")
    grant_tool(session, user_id=int(user.id), tool_id=int(ridge.id))
    grant_tool(session, user_id=int(user.id), tool_id=int(orbit.id))

    start_timed_session(session, user_id=int(user.id), tool_id=int(orbit.id))
    assert (
        get_active_timed_session(
            session,
            user_id=int(user.id),
            action_keys=(ACTION_KEY_ORBIT_SURVEY,),
        )
        is not None
    )

    with pytest.raises(ValidationError, match="Orbit Survey is already in use"):
        start_timed_session(session, user_id=int(user.id), tool_id=int(ridge.id))


def test_start_expedition_drivetrain_session(client, session: Session) -> None:
    user = _user(session)
    drive = _tool(session, name="Expedition Drivetrain", action="Ride")
    grant_tool(session, user_id=int(user.id), tool_id=int(drive.id))
    headers = auth_headers(user)

    first = client.post(
        f"/api/v1/tools/{drive.id}/sessions",
        headers=headers,
    )
    assert first.status_code in (201, 202), first.text
    body = first.json()
    assert body["action_key"] == ACTION_KEY_EXPEDITION_DRIVETRAIN
    assert body["status"] == SESSION_STATUS_ACTIVE
    mods = body["params"]["modifies_main_params"]["using"]["field_survey"]
    assert mods["discovery_max_speed_kmh"] == {"op": "multiply", "value": 3.0}
    assert mods["visibility_distance_m"] == {"op": "multiply", "value": 0.9}
    assert mods["discovery_chance"] == {"op": "multiply", "value": 0.9}


def test_start_trail_striders_session(client, session: Session) -> None:
    user = _user(session)
    tool = _tool(session, name="Trail Striders", action="Run")
    grant_tool(session, user_id=int(user.id), tool_id=int(tool.id))
    headers = auth_headers(user)

    res = client.post(f"/api/v1/tools/{tool.id}/sessions", headers=headers)
    assert res.status_code in (201, 202), res.text
    body = res.json()
    assert body["action_key"] == "trail_striders"
    mods = body["params"]["modifies_main_params"]["using"]["field_survey"]
    assert mods["discovery_max_speed_kmh"] == {"op": "multiply", "value": 2.0}
    assert mods["visibility_distance_m"] == {"op": "multiply", "value": 0.95}


def test_start_canyon_throttle_session(client, session: Session) -> None:
    user = _user(session)
    tool = _tool(session, name="Canyon Throttle", action="Throttle")
    grant_tool(session, user_id=int(user.id), tool_id=int(tool.id))
    headers = auth_headers(user)

    res = client.post(f"/api/v1/tools/{tool.id}/sessions", headers=headers)
    assert res.status_code in (201, 202), res.text
    body = res.json()
    assert body["action_key"] == "canyon_throttle"
    mods = body["params"]["modifies_main_params"]["using"]["field_survey"]
    assert mods["discovery_max_speed_kmh"] == {"op": "multiply", "value": 4.0}
    assert mods["visibility_distance_m"] == {"op": "multiply", "value": 0.85}


def test_start_overland_chassis_session(client, session: Session) -> None:
    user = _user(session)
    tool = _tool(session, name="Overland Chassis", action="Drive")
    grant_tool(session, user_id=int(user.id), tool_id=int(tool.id))
    headers = auth_headers(user)

    res = client.post(f"/api/v1/tools/{tool.id}/sessions", headers=headers)
    assert res.status_code in (201, 202), res.text
    body = res.json()
    assert body["action_key"] == "overland_chassis"
    mods = body["params"]["modifies_main_params"]["using"]["field_survey"]
    assert mods["discovery_max_speed_kmh"] == {"op": "multiply", "value": 5.0}
    assert mods["visibility_distance_m"] == {"op": "multiply", "value": 0.8}


def test_tool_actions_yaml_loads_expedition_drivetrain_knobs() -> None:
    get_game_config.cache_clear()
    cfg = get_game_config().tool_actions.expedition_drivetrain
    assert cfg.duration_minutes == 60
    speed = cfg.site_discovery_mod("discovery_max_speed_kmh")
    assert speed == ParamModifier(op="multiply", value=3.0)
    assert cfg.site_discovery_mod("visibility_distance_m") == ParamModifier(
        op="multiply", value=0.9
    )
    assert cfg.site_discovery_mod("discovery_chance") == ParamModifier(
        op="multiply", value=0.9
    )
    mods = cfg.modifies_main_params
    assert mods is not None
    assert mods.params_for("using", "field_survey")[
        "visibility_distance_m"
    ] == ParamModifier(op="multiply", value=0.9)

"""Tests for Nocturne Lens night-gated main-param buffs."""

from __future__ import annotations

from datetime import datetime
from functools import partial

import pytest
from sqlmodel import Session, select

from app.features.game_config.domain import get_game_config
from app.features.sites.domain.discovery_params import resolve_site_discovery_params
from app.features.tools.application.actions.tool_session import start_timed_session
from app.features.tools.models.tool_session import (
    ACTION_KEY_NOCTURNE_LENS,
    SESSION_STATUS_ACTIVE,
    SESSION_STATUS_CANCELLED,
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

_user = partial(make_user, username="nocturne")
_tool = partial(make_tool_type, name="Nocturne Lens", scientific_tool="night-vision goggles", action="Pierce", rarity=2)


def _stub_overcast_weather(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_tool_actions_yaml_loads_nocturne_lens_knobs() -> None:
    get_game_config.cache_clear()
    cfg = get_game_config().tool_actions.nocturne_lens
    assert cfg.duration_minutes > 0
    assert cfg.active_weather_times == ("night",)
    assert cfg.site_discovery_mod("visibility_distance_m") is not None
    assert cfg.site_discovery_mod("discovery_chance") is not None
    assert cfg.site_discovery_mod("discovery_max_speed_kmh") is None


def test_start_nocturne_rejects_off_night(
    client, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    get_game_config.cache_clear()
    monkeypatch.setattr(
        "app.features.tools.application.actions.tool_session.timed.period_at",
        lambda **_: "dusk",
    )
    user = _user(session)
    tool = _tool(session)
    grant_tool(session, user_id=int(user.id), tool_id=int(tool.id))
    headers = auth_headers(user)

    resp = client.post(
        f"/api/v1/tools/{tool.id}/sessions",
        headers=headers,
        json={"lat": 50.0, "lon": 4.0},
    )
    assert resp.status_code == 400
    assert "night" in resp.json()["detail"].lower()


def test_start_nocturne_at_night_snapshots_gate(
    client, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    get_game_config.cache_clear()
    monkeypatch.setattr(
        "app.features.tools.application.actions.tool_session.timed.period_at",
        lambda **_: "night",
    )
    user = _user(session)
    tool = _tool(session)
    grant_tool(session, user_id=int(user.id), tool_id=int(tool.id))
    headers = auth_headers(user)

    resp = client.post(
        f"/api/v1/tools/{tool.id}/sessions",
        headers=headers,
        json={"lat": 50.0, "lon": 4.0},
    )
    assert resp.status_code in (201, 202), resp.text
    body = resp.json()
    assert body["action_key"] == ACTION_KEY_NOCTURNE_LENS
    assert body["status"] == SESSION_STATUS_ACTIVE
    assert body["params"]["active_weather_times"] == ["night"]
    mods = body["params"]["modifies_main_params"]["using"]["field_survey"]
    cfg = get_game_config().tool_actions.nocturne_lens
    for key in ("visibility_distance_m", "discovery_chance"):
        expected = cfg.site_discovery_mod(key)
        assert expected is not None
        assert mods[key] == {"op": expected.op, "value": expected.value}


def test_nocturne_boosts_at_night_and_autostops_at_dusk(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    get_game_config.cache_clear()
    _stub_overcast_weather(monkeypatch)
    user = _user(session, username="nightboost")
    tool = _tool(session)
    grant_tool(session, user_id=int(user.id), tool_id=int(tool.id))
    site = make_site(session, site_id=91001, lat=50.0, lon=4.0)

    monkeypatch.setattr(
        "app.features.tools.application.actions.tool_session.timed.period_at",
        lambda **_: "night",
    )
    monkeypatch.setattr(
        "app.features.sites.domain.discovery_params.period_at",
        lambda **_: "night",
    )
    row = start_timed_session(
        session,
        user_id=int(user.id),
        tool_id=int(tool.id),
        lat=50.0,
        lon=4.0,
    )
    assert row.status == SESSION_STATUS_ACTIVE
    assert row.params_json.get("active_weather_times") == ["night"]

    night_params = resolve_site_discovery_params(
        session,
        user_id=int(user.id),
        site=site,
        lat=50.0,
        lon=4.0,
    )
    from app.features.progression.application.main_params import (
        apply_ambient_modifiers,
        apply_modifier,
        resolve_site_discovery_main_params,
    )

    disc = get_game_config().site_discovery
    nocturne = get_game_config().tool_actions.nocturne_lens
    night_dist_mods = list(
        (disc.weather_time_modifiers.get("visibility_distance_m") or {}).get(
            "night", []
        )
    )
    night_chance_mods = list(
        (disc.weather_time_modifiers.get("discovery_chance") or {}).get("night", [])
    )
    dist_tool = nocturne.site_discovery_mod("visibility_distance_m")
    chance_tool = nocturne.site_discovery_mod("discovery_chance")
    assert dist_tool is not None and chance_tool is not None
    expected_dist = apply_ambient_modifiers(
        float(disc.visibility_distance_m), night_dist_mods
    )
    expected_dist = apply_modifier(expected_dist, dist_tool)
    expected_chance = apply_ambient_modifiers(
        float(disc.discovery_chance), night_chance_mods
    )
    expected_chance = apply_modifier(expected_chance, chance_tool)
    expected_chance = min(1.0, max(0.0, expected_chance))
    assert night_params.visibility_distance_m == pytest.approx(expected_dist)
    assert night_params.base_discovery_chance == pytest.approx(expected_chance)

    monkeypatch.setattr(
        "app.features.sites.domain.discovery_params.period_at",
        lambda **_: "dusk",
    )
    dusk_params = resolve_site_discovery_params(
        session,
        user_id=int(user.id),
        site=site,
        lat=50.0,
        lon=4.0,
    )
    session.refresh(row)
    assert row.status == SESSION_STATUS_CANCELLED
    # Tool auto-stopped; dusk ambient from config only.
    dusk_resolved = resolve_site_discovery_main_params(
        skill_level=1, weather_time="dusk"
    )
    assert dusk_params.visibility_distance_m == pytest.approx(
        dusk_resolved["visibility_distance_m"]
    )
    assert dusk_params.base_discovery_chance == pytest.approx(
        dusk_resolved["discovery_chance"]
    )

    rows = session.exec(select(ToolSession)).all()
    assert len(rows) == 1
    assert rows[0].status == SESSION_STATUS_CANCELLED

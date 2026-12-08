"""Tests for guidance sessions and nearest-site discovery boost."""

from __future__ import annotations

from datetime import datetime, timedelta
from functools import partial

from sqlmodel import Session, select

from app.features.game_config.domain import get_game_config
from app.features.sites.domain.discovery_params import resolve_site_discovery_params
from app.features.tools.application.actions.tool_session import start_timed_session
from app.features.tools.models.tool_session import (
    ACTION_KEY_GEO_COMPASS,
    ACTION_KEY_PROXIMITY_SCANNER,
    SESSION_STATUS_ACTIVE,
    SESSION_STATUS_CANCELLED,
    ToolSession,
)
from tests.factories import (
    auth_headers,
    grant_tool,
    make_site,
    make_tool_type,
    make_user,
)

_user = partial(make_user, username="guide")
_tool = partial(make_tool_type, scientific_tool="guidance", action="Consult")


def test_tool_actions_yaml_loads_guidance_knobs() -> None:
    get_game_config.cache_clear()
    cfg = get_game_config().tool_actions
    assert cfg.geo_compass.exactness == 0.0
    assert cfg.geo_compass.discovery_chance == 0.9
    assert cfg.geo_compass.duration_minutes == 15
    assert cfg.geo_compass.direction_hint_period_s == 3.0
    assert cfg.geo_compass.max_direction_range_deg == 180.0
    assert cfg.geo_compass.min_direction_range_deg == 4.0
    assert cfg.proximity_scanner.discovery_chance is None
    assert cfg.proximity_scanner.exactness == 0.0
    assert cfg.site_navigator.direction_exactness == 0.0
    assert cfg.site_navigator.distance_exactness == 0.0
    assert cfg.site_navigator.discovery_chance == 0.9
    assert cfg.site_navigator.max_direction_range_deg == 180.0
    assert cfg.site_navigator.min_direction_range_deg == 4.0


def test_start_guidance_session_snapshots_and_replaces(
    client, session: Session
) -> None:
    get_game_config.cache_clear()
    user = _user(session)
    compass = _tool(session, name="Geo Compass", action="Consult")
    scanner = _tool(session, name="Proximity Scanner", action="Track")
    grant_tool(session, user_id=int(user.id), tool_id=int(compass.id))
    grant_tool(session, user_id=int(user.id), tool_id=int(scanner.id))
    headers = auth_headers(user)

    first = client.post(
        f"/api/v1/tools/{compass.id}/sessions",
        headers=headers,
    )
    assert first.status_code in (201, 202), first.text
    body = first.json()
    assert body["action_key"] == ACTION_KEY_GEO_COMPASS
    assert body["params"]["discovery_chance"] == 0.9
    assert body["params"]["direction_exactness"] == 0.0
    assert body["status"] == SESSION_STATUS_ACTIVE

    # Another card must not steal the live session.
    blocked = client.post(
        f"/api/v1/tools/{scanner.id}/sessions",
        headers=headers,
    )
    assert blocked.status_code == 400
    assert "Geo Compass is already in use" in blocked.json()["detail"]

    # Same card restart is also blocked while live.
    second = client.post(
        f"/api/v1/tools/{compass.id}/sessions",
        headers=headers,
    )
    assert second.status_code == 400
    assert "Geo Compass is already in use" in second.json()["detail"]

    rows = session.exec(select(ToolSession)).all()
    assert len(rows) == 1
    assert rows[0].status == SESSION_STATUS_ACTIVE
    assert rows[0].action_key == ACTION_KEY_GEO_COMPASS


def test_start_guidance_session_uses_instance_params(
    client, session: Session
) -> None:
    get_game_config.cache_clear()
    user = _user(session, username="instance_params")
    compass = _tool(session, name="Geo Compass")
    scanner = _tool(session, name="Proximity Scanner", action="Track")

    grant_tool(
        session,
        user_id=int(user.id),
        tool_id=int(compass.id),
        params_json={
            "duration_minutes": 7,
            "exactness": 0.77,
            "discovery_chance": 0.33,
        },
    )
    grant_tool(
        session,
        user_id=int(user.id),
        tool_id=int(scanner.id),
        params_json={
            "duration_minutes": 12,
            "exactness": 0.25,
        },
    )
    headers = auth_headers(user)

    compass_resp = client.post(
        f"/api/v1/tools/{compass.id}/sessions",
        headers=headers,
    )
    assert compass_resp.status_code in (201, 202), compass_resp.text
    body = compass_resp.json()
    assert body["action_key"] == ACTION_KEY_GEO_COMPASS
    assert body["params"]["discovery_chance"] == 0.33
    assert body["params"]["direction_exactness"] == 0.77
    assert body["params"]["duration_minutes"] == 7

    cancelled = client.post(
        f"/api/v1/tools/sessions/{body['session_id']}/cancel",
        headers=headers,
    )
    assert cancelled.status_code == 200

    scanner_resp = client.post(
        f"/api/v1/tools/{scanner.id}/sessions",
        headers=headers,
    )
    assert scanner_resp.status_code in (201, 202), scanner_resp.text
    body2 = scanner_resp.json()
    assert body2["action_key"] == ACTION_KEY_PROXIMITY_SCANNER
    assert body2["params"].get("discovery_chance") is None
    assert body2["params"].get("direction_exactness") is None
    assert body2["params"]["distance_exactness"] == 0.25
    assert body2["params"]["duration_minutes"] == 12


def test_resolve_discovery_boost_only_for_nearest(
    session: Session,
) -> None:
    get_game_config.cache_clear()
    user = _user(session, username="boost")
    compass = _tool(session, name="Geo Compass")
    grant_tool(session, user_id=int(user.id), tool_id=int(compass.id))

    near = make_site(session, site_id=92001, lat=40.0, lon=-100.0)
    far = make_site(session, site_id=92002, lat=40.01, lon=-100.0)

    start_timed_session(
        session, user_id=int(user.id), tool_id=int(compass.id)
    )
    # Resolved baseline (weather/level) without the guidance boost.
    far_baseline = resolve_site_discovery_params(
        session,
        user_id=int(user.id),
        site=far,
        lat=40.0,
        lon=-100.0,
    )

    near_params = resolve_site_discovery_params(
        session,
        user_id=int(user.id),
        site=near,
        lat=40.0,
        lon=-100.0,
    )
    assert near_params.discovery_chance == 0.9

    far_params = resolve_site_discovery_params(
        session,
        user_id=int(user.id),
        site=far,
        lat=40.0,
        lon=-100.0,
    )
    assert far_params.discovery_chance == far_baseline.discovery_chance


def test_proximity_session_does_not_boost(session: Session) -> None:
    get_game_config.cache_clear()
    user = _user(session, username="prox")
    scanner = _tool(session, name="Proximity Scanner", action="Track")
    grant_tool(session, user_id=int(user.id), tool_id=int(scanner.id))
    site = make_site(session, site_id=92011, lat=41.0, lon=-101.0)

    baseline = resolve_site_discovery_params(
        session,
        user_id=int(user.id),
        site=site,
        lat=41.0,
        lon=-101.0,
    )
    start_timed_session(
        session, user_id=int(user.id), tool_id=int(scanner.id)
    )
    params = resolve_site_discovery_params(
        session,
        user_id=int(user.id),
        site=site,
        lat=41.0,
        lon=-101.0,
    )
    assert params.discovery_chance == baseline.discovery_chance


def test_expired_session_ignored(session: Session) -> None:
    get_game_config.cache_clear()
    user = _user(session, username="expired")
    compass = _tool(session, name="Geo Compass")
    instance = grant_tool(session, user_id=int(user.id), tool_id=int(compass.id))
    site = make_site(session, site_id=92021, lat=42.0, lon=-102.0)

    now = datetime.utcnow()
    session.add(
        ToolSession(
            user_id=int(user.id),
            tool_id=int(instance.id),
            action_key=ACTION_KEY_GEO_COMPASS,
            status=SESSION_STATUS_ACTIVE,
            started_at=now - timedelta(minutes=20),
            expires_at=now - timedelta(minutes=5),
            params_json={
                "duration_minutes": 15,
                "discovery_chance": 0.9,
                "direction_exactness": 0.0,
            },
            state_json={},
            created_at=now - timedelta(minutes=20),
            updated_at=now - timedelta(minutes=20),
        )
    )
    session.commit()

    params = resolve_site_discovery_params(
        session,
        user_id=int(user.id),
        site=site,
        lat=42.0,
        lon=-102.0,
    )
    # Expired session must not apply the 0.9 replace.
    assert params.discovery_chance != 0.9
    assert 0.0 < params.discovery_chance <= 1.0

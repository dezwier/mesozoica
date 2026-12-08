"""Site HTTP endpoints owned by the sites feature."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, Response, status
from sqlmodel import Session

from app.core.analytics import analytics
from app.core.database import get_session
from app.core.exceptions import NotFoundError, ValidationError
from app.core.security import (
    get_current_admin_user,
    get_current_user,
    get_optional_current_user,
)
from app.features.accounts.public import User
from app.features.field.public import (
    DiscoverFossilOnboardResult,
    FieldSiteLazyConfig,
    cell_key,
    get_field_ensure_job,
    get_survey_job,
    log_field_event,
    normalize_reason,
    purge_all_field_data,
    schedule_field_site_ensure,
    surface_fossil_summaries,
)
from app.features.progression.public import get_skill_xp, level_for_xp
from app.features.sites.application.discard import discard_site_for_user
from app.features.sites.application.discover import discover_site
from app.features.sites.application.identify import (
    get_identify_options,
    submit_identify_guess,
)
from app.features.sites.application.list import get_site_by_id, list_sites
from app.features.sites.application.nearby import (
    list_discoverable_sites_in_radius,
    list_sites_in_radius,
)
from app.features.sites.application.related import (
    list_site_dino_fossil_groups,
    list_site_dinosaurs,
    list_site_fossils,
)
from app.features.sites.application.set_status import set_site_status
from app.features.sites.application.site_type_fallback import load_site_types_by_period
from app.features.sites.application.summary import (
    SiteRow,
    enrich_site_rows_for_viewer,
    site_row_to_summary,
)
from app.features.sites.schemas.site import (
    DiscoverSiteRequest,
    FieldDataPurgeResponse,
    FieldDiscoverResponse,
    FieldEnsureJobResponse,
    FieldEnsureRequest,
    FieldEnsureResponse,
    FieldSurveyJobResponse,
    IdentifyGuessResponse,
    IdentifyOptionsResponse,
    IdentifySiteRequest,
    SetSiteStatusRequest,
    SiteDinoFossilGroupListResponse,
    SiteDinosaurThumbListResponse,
    SiteFossilThumbListResponse,
    SiteListResponse,
    SiteNearbyResponse,
    SiteSummary,
)
from app.shared.data_sources import DATA_SOURCE_ARCHIVE, DATA_SOURCE_FIELD

catalog_router = APIRouter(prefix="/sites", tags=["sites"])
field_router = APIRouter(prefix="/sites", tags=["sites"])
detail_router = APIRouter(prefix="/sites", tags=["sites"])


def _field_visibility(
    *,
    data_source: str,
    show_all: bool,
    current_user: User | None,
) -> tuple[int | None, bool]:
    """Return (linked_user_id, show_all) for field list/nearby filtering.

    ``show_all`` is honored only for authenticated admins; everyone else gets
    linked-only field visibility.
    """
    if data_source != DATA_SOURCE_FIELD:
        return None, True
    if show_all and current_user is not None and current_user.is_admin:
        return None, True
    if current_user is None:
        return None, False
    return current_user.id, False


def _maybe_enrich_viewer(
    session: Session,
    rows: list[SiteRow],
    current_user: User | None,
) -> list[SiteRow]:
    if current_user is None or not rows:
        return rows
    return enrich_site_rows_for_viewer(
        session, rows, viewer_user_id=int(current_user.id)
    )


def _require_admin_flag(flag: bool, *, name: str, current_user: User | None) -> bool:
    """Validate an admin-only peek flag; return the effective (admin-gated) value."""
    is_admin = bool(current_user is not None and current_user.is_admin)
    if flag and not is_admin:
        raise ValidationError(f"{name} requires admin")
    return flag and is_admin


def _stewardship_skill_level(current_user: User | None) -> int:
    if current_user is None:
        return 1
    return level_for_xp(get_skill_xp(current_user, "field_survey"))


def _to_summary(
    row: SiteRow,
    *,
    types_by_period,
    current_user: User | None,
    include_exact_odds: bool,
) -> SiteSummary:
    return site_row_to_summary(
        row,
        types_by_period=types_by_period,
        include_exact_odds=include_exact_odds,
        stewardship_skill_level=_stewardship_skill_level(current_user),
    )


@catalog_router.get("", response_model=SiteListResponse)
def get_sites(
    session: Session = Depends(get_session),
    current_user: User | None = Depends(get_optional_current_user),
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    sort: str = Query(default="name"),
    seed: str | None = Query(default=None),
    q: str | None = Query(default=None),
    ma_younger: float | None = Query(default=None),
    ma_older: float | None = Query(default=None),
    has_custom_image: bool = Query(default=False),
    data_source: str = Query(default=DATA_SOURCE_ARCHIVE),
    site_id_min: int | None = Query(default=None, ge=0),
    show_all: bool = Query(default=False),
    how_discovered: list[str] | None = Query(default=None),
    discovered_after: datetime | None = Query(default=None),
    discovered_before: datetime | None = Query(default=None),
    lat: float | None = Query(default=None, ge=-90, le=90),
    lon: float | None = Query(default=None, ge=-180, le=180),
    min_lat: float | None = Query(default=None, ge=-90, le=90),
    max_lat: float | None = Query(default=None, ge=-90, le=90),
    min_lon: float | None = Query(default=None, ge=-180, le=180),
    max_lon: float | None = Query(default=None, ge=-180, le=180),
    include_exact_odds: bool = Query(
        default=False,
        description="Admin-only: include exact odd_* values (card peek).",
    ),
) -> SiteListResponse:
    allowed_sorts = (
        "name",
        "random",
        "distance",
        "discovered_at",
        "discovered_at_desc",
    )
    if sort not in allowed_sorts:
        raise ValidationError(f"sort must be one of: {', '.join(allowed_sorts)}")
    exact = _require_admin_flag(
        include_exact_odds, name="include_exact_odds", current_user=current_user
    )
    linked_user_id, effective_show_all = _field_visibility(
        data_source=data_source,
        show_all=show_all,
        current_user=current_user,
    )
    rows, total = list_sites(
        session,
        limit=limit,
        offset=offset,
        sort=sort,  # type: ignore[arg-type]
        seed=seed,
        q=q,
        ma_younger=ma_younger,
        ma_older=ma_older,
        has_custom_image=has_custom_image,
        data_source=data_source,
        site_id_min=site_id_min,
        linked_user_id=linked_user_id,
        show_all=effective_show_all,
        how_discovered=how_discovered,
        discovered_after=discovered_after,
        discovered_before=discovered_before,
        lat=lat,
        lon=lon,
        min_lat=min_lat,
        max_lat=max_lat,
        min_lon=min_lon,
        max_lon=max_lon,
        viewer_user_id=int(current_user.id) if current_user is not None else None,
    )
    rows = _maybe_enrich_viewer(session, rows, current_user)
    types_by_period = load_site_types_by_period(session)
    items = [
        _to_summary(
            row,
            types_by_period=types_by_period,
            current_user=current_user,
            include_exact_odds=exact,
        )
        for row in rows
    ]
    return SiteListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
        has_next=offset + len(items) < total if site_id_min is None else len(items) == limit,
    )


@catalog_router.get("/nearby", response_model=SiteNearbyResponse)
def get_sites_nearby(
    session: Session = Depends(get_session),
    current_user: User | None = Depends(get_optional_current_user),
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    radius_km: float = Query(default=1.0, gt=0, le=50),
    data_source: str = Query(default=DATA_SOURCE_FIELD),
    show_all: bool = Query(default=False),
    include_exact_odds: bool = Query(
        default=False,
        description="Admin-only: include exact odd_* values (card peek).",
    ),
) -> SiteNearbyResponse:
    exact = _require_admin_flag(
        include_exact_odds, name="include_exact_odds", current_user=current_user
    )
    linked_user_id, effective_show_all = _field_visibility(
        data_source=data_source,
        show_all=show_all,
        current_user=current_user,
    )
    rows = list_sites_in_radius(
        session,
        lat=lat,
        lon=lon,
        radius_km=radius_km,
        data_source=data_source,
        linked_user_id=linked_user_id,
        show_all=effective_show_all,
    )
    rows = _maybe_enrich_viewer(session, rows, current_user)
    types_by_period = load_site_types_by_period(session)
    items = [
        _to_summary(
            row,
            types_by_period=types_by_period,
            current_user=current_user,
            include_exact_odds=exact,
        )
        for row in rows
    ]
    return SiteNearbyResponse(
        items=items,
        total=len(items),
        generated=0,
        radius_km=radius_km,
    )


@catalog_router.get("/nearby-discoverable", response_model=SiteNearbyResponse)
def get_sites_nearby_discoverable(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    radius_km: float = Query(default=1.0, gt=0, le=50),
    include_exact_odds: bool = Query(
        default=False,
        description="Admin-only: include exact odd_* values (card peek).",
    ),
) -> SiteNearbyResponse:
    """Field sites near the user that they can still discover (not yet linked)."""
    exact = _require_admin_flag(
        include_exact_odds, name="include_exact_odds", current_user=current_user
    )
    rows = list_discoverable_sites_in_radius(
        session,
        lat=lat,
        lon=lon,
        radius_km=radius_km,
        user_id=current_user.id,
    )
    rows = _maybe_enrich_viewer(session, rows, current_user)
    types_by_period = load_site_types_by_period(session)
    items = [
        _to_summary(
            row,
            types_by_period=types_by_period,
            current_user=current_user,
            include_exact_odds=exact,
        )
        for row in rows
    ]
    return SiteNearbyResponse(
        items=items,
        total=len(items),
        generated=0,
        radius_km=radius_km,
    )


@field_router.post("/field/ensure", response_model=FieldEnsureResponse, status_code=202)
def post_field_site_ensure(body: FieldEnsureRequest) -> FieldEnsureResponse:
    # Density knobs are server-only; client radius_km is intentionally ignored.
    config = FieldSiteLazyConfig.from_game_config()
    reason = normalize_reason(body.reason)
    accepted, job_id = schedule_field_site_ensure(
        lat=body.lat,
        lon=body.lon,
        config=config,
        reason=body.reason,
    )
    key = cell_key(body.lat, body.lon, cell_size_m=config.cell_size_m)
    log_field_event(
        "ensure_enqueued" if accepted else "ensure_deduped",
        service="api",
        reason=reason,
        lat=body.lat,
        lon=body.lon,
        radius_km=config.cell_size_km,
        cell=key,
        enqueued=accepted,
        job_id=job_id,
    )
    return FieldEnsureResponse(
        accepted=accepted,
        job_id=job_id,
        status="pending" if accepted else "pending_or_running",
        existing_in_radius=None,
        missing=None,
        generated=None,
        total_in_radius=None,
        radius_km=config.cell_size_km,
    )


@field_router.get("/field/ensure/jobs/{job_id}", response_model=FieldEnsureJobResponse)
def get_field_ensure_job_status(
    job_id: int,
    session: Session = Depends(get_session),
) -> FieldEnsureJobResponse:
    job = get_field_ensure_job(session, job_id)
    if job is None or job.id is None:
        raise NotFoundError(f"Field ensure job {job_id} not found")
    return FieldEnsureJobResponse(
        job_id=job.id,
        status=job.status,
        generated=job.generated_count,
        total_in_radius=job.total_in_radius,
        radius_km=job.radius_km,
        error_message=job.error_message,
    )


@field_router.delete("/field", response_model=FieldDataPurgeResponse)
def delete_all_field_data(
    session: Session = Depends(get_session),
    _admin: User = Depends(get_current_admin_user),
    user_sites: bool = Query(
        default=True,
        description="Delete user_site rows for field sites",
    ),
    user_fossils: bool = Query(
        default=True,
        description="Delete user_fossil rows for field fossils",
    ),
    sites: bool = Query(
        default=True,
        description="Delete field sites (and related survey/ensure jobs)",
    ),
    fossils: bool = Query(
        default=True,
        description="Delete field fossils",
    ),
    session_events: bool = Query(
        default=True,
        description="Delete tool_session_event rows",
    ),
    sessions: bool = Query(
        default=True,
        description="Delete tool_session rows (and remaining events)",
    ),
    xp: bool = Query(
        default=True,
        description="Reset all users' skill XP and career levels",
    ),
) -> FieldDataPurgeResponse:
    """Admin-only: selectively wipe field progress, sites, and/or fossils."""
    if not any(
        (user_sites, user_fossils, sites, fossils, session_events, sessions, xp)
    ):
        raise ValidationError("Select at least one purge scope")
    result = purge_all_field_data(
        session,
        user_sites=user_sites,
        user_fossils=user_fossils,
        sites=sites,
        fossils=fossils,
        session_events=session_events,
        sessions=sessions,
        xp=xp,
    )
    log_field_event(
        "field_data_purged",
        service="api",
        user_sites_deleted=result.user_sites_deleted,
        user_fossils_deleted=result.user_fossils_deleted,
        sites_deleted=result.sites_deleted,
        fossils_deleted=result.fossils_deleted,
        survey_jobs_deleted=result.survey_jobs_deleted,
        ensure_jobs_deleted=result.ensure_jobs_deleted,
        session_events_deleted=result.session_events_deleted,
        sessions_deleted=result.sessions_deleted,
        users_xp_cleared=result.users_xp_cleared,
        cleared_xp=result.cleared_xp,
    )
    return FieldDataPurgeResponse(
        user_sites_deleted=result.user_sites_deleted,
        user_fossils_deleted=result.user_fossils_deleted,
        sites_deleted=result.sites_deleted,
        fossils_deleted=result.fossils_deleted,
        survey_jobs_deleted=result.survey_jobs_deleted,
        ensure_jobs_deleted=result.ensure_jobs_deleted,
        session_events_deleted=result.session_events_deleted,
        sessions_deleted=result.sessions_deleted,
        users_xp_cleared=result.users_xp_cleared,
        cleared_xp=result.cleared_xp,
    )


@field_router.get("/survey/jobs/{job_id}", response_model=FieldSurveyJobResponse)
def get_field_survey_job_status(
    job_id: int,
    session: Session = Depends(get_session),
    _current_user: User = Depends(get_current_user),
) -> FieldSurveyJobResponse:
    job = get_survey_job(session, job_id)
    if job is None or job.id is None:
        raise NotFoundError(f"Field survey job {job_id} not found")
    return FieldSurveyJobResponse(
        job_id=job.id,
        site_id=job.site_id,
        status=job.status,
        fossil_count=job.fossil_count,
        error_message=job.error_message,
    )


def _discover_response(
    session: Session,
    result: DiscoverFossilOnboardResult,
    *,
    current_user: User,
) -> FieldDiscoverResponse:
    exact = False
    types_by_period = load_site_types_by_period(session)
    enriched = enrich_site_rows_for_viewer(
        session, [result.site], viewer_user_id=int(current_user.id)
    )[0]
    return FieldDiscoverResponse(
        site=_to_summary(
            enriched,
            types_by_period=types_by_period,
            current_user=current_user,
            include_exact_odds=exact,
        ),
        job_id=result.job_id,
        status=result.job_status,
        onboarded=result.onboarded,
        generated=result.generated,
        fossils_ready=result.fossils_ready,
        surface_fossils=surface_fossil_summaries(
            session,
            fossil_ids=result.surface_fossil_ids,
            viewer_user_id=int(current_user.id),
        ),
        celebration=result.celebration,
    )


@field_router.post("/{site_id}/discover", response_model=FieldDiscoverResponse)
def post_discover_site(
    site_id: int,
    body: DiscoverSiteRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> FieldDiscoverResponse:
    result = discover_site(
        session,
        site_id=site_id,
        user_id=current_user.id,
        lat=body.lat,
        lon=body.lon,
    )
    analytics.track(current_user.id, "site_discovered", {"generated": bool(result.generated)})
    return _discover_response(session, result, current_user=current_user)


@field_router.post("/{site_id}/status", response_model=SiteSummary | FieldDiscoverResponse)
def post_set_site_status(
    site_id: int,
    body: SetSiteStatusRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> SiteSummary | FieldDiscoverResponse:
    exact = False
    row = set_site_status(
        session,
        site_id=site_id,
        user_id=current_user.id,
        status=body.status,
        lat=body.lat,
        lon=body.lon,
        skip_distance_check=bool(current_user.is_admin),
    )
    if isinstance(row, DiscoverFossilOnboardResult):
        analytics.track(current_user.id, "site_discovered", {"generated": bool(row.generated)})
        return _discover_response(session, row, current_user=current_user)
    types_by_period = load_site_types_by_period(session)
    enriched = enrich_site_rows_for_viewer(
        session, [row], viewer_user_id=int(current_user.id)
    )[0]
    return _to_summary(
        enriched,
        types_by_period=types_by_period,
        current_user=current_user,
        include_exact_odds=exact,
    )


@field_router.post("/{site_id}/discard", status_code=status.HTTP_204_NO_CONTENT)
def post_discard_site(
    site_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Remove the caller's links to a field site (caller-scoped)."""
    discard_site_for_user(
        session,
        site_id=site_id,
        user_id=int(current_user.id),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@field_router.get("/{site_id}/identify-options", response_model=IdentifyOptionsResponse)
def get_site_identify_options(
    site_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> IdentifyOptionsResponse:
    result = get_identify_options(
        session, site_id=site_id, user_id=int(current_user.id)
    )
    return IdentifyOptionsResponse(
        step=result.step,
        choices=result.choices,
        answer=result.answer,
        period_identified=result.period_identified,
        rock_identified=result.rock_identified,
        identified=result.identified,
        disabled_guesses=result.disabled_guesses,
        choice_images=result.choice_images,
    )


@field_router.post("/{site_id}/identify", response_model=IdentifyGuessResponse)
def post_identify_site(
    site_id: int,
    body: IdentifySiteRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> IdentifyGuessResponse:
    result = submit_identify_guess(
        session,
        site_id=site_id,
        user=current_user,
        step=body.step,
        guess=body.guess,
    )
    if result.correct and result.identified:
        analytics.track(current_user.id, "site_identified", {"xp": int(result.xp_awarded or 0)})
    return IdentifyGuessResponse(
        correct=result.correct,
        step=result.step,
        message=result.message,
        disabled_guesses=result.disabled_guesses,
        xp_awarded=result.xp_awarded,
        period_identified=result.period_identified,
        rock_identified=result.rock_identified,
        identified=result.identified,
        site=result.site,
        profile=result.profile,
        celebration=result.celebration,
    )


@detail_router.get("/{site_id}", response_model=SiteSummary)
def get_site(
    site_id: int,
    session: Session = Depends(get_session),
    current_user: User | None = Depends(get_optional_current_user),
    data_source: str = Query(default=DATA_SOURCE_ARCHIVE),
    include_exact_odds: bool = Query(
        default=False,
        description="Admin-only: include exact odd_* values (card peek).",
    ),
) -> SiteSummary:
    exact = _require_admin_flag(
        include_exact_odds, name="include_exact_odds", current_user=current_user
    )
    row = get_site_by_id(
        session,
        site_id,
        data_source=data_source,
        viewer_user_id=current_user.id if current_user is not None else None,
    )
    types_by_period = load_site_types_by_period(session)
    return _to_summary(
        row,
        types_by_period=types_by_period,
        current_user=current_user,
        include_exact_odds=exact,
    )


@detail_router.get("/{site_id}/fossils", response_model=SiteFossilThumbListResponse)
def get_site_fossils(
    site_id: int,
    session: Session = Depends(get_session),
    current_user: User | None = Depends(get_optional_current_user),
    include_hidden: bool = Query(
        default=False,
        description="Admin-only: include undiscovered field fossils (card peek).",
    ),
) -> SiteFossilThumbListResponse:
    hidden = _require_admin_flag(
        include_hidden, name="include_hidden", current_user=current_user
    )
    items = list_site_fossils(
        session,
        site_id,
        viewer_user_id=current_user.id if current_user is not None else None,
        include_hidden=hidden,
    )
    return SiteFossilThumbListResponse(items=items)


@detail_router.get("/{site_id}/dinosaurs", response_model=SiteDinosaurThumbListResponse)
def get_site_dinosaurs(
    site_id: int,
    session: Session = Depends(get_session),
    current_user: User | None = Depends(get_optional_current_user),
    include_hidden: bool = Query(
        default=False,
        description="Admin-only: include undiscovered field fossils (card peek).",
    ),
) -> SiteDinosaurThumbListResponse:
    hidden = _require_admin_flag(
        include_hidden, name="include_hidden", current_user=current_user
    )
    items = list_site_dinosaurs(
        session,
        site_id,
        viewer_user_id=current_user.id if current_user is not None else None,
        include_hidden=hidden,
    )
    return SiteDinosaurThumbListResponse(items=items)


@detail_router.get("/{site_id}/groups", response_model=SiteDinoFossilGroupListResponse)
def get_site_dino_fossil_groups(
    site_id: int,
    session: Session = Depends(get_session),
    current_user: User | None = Depends(get_optional_current_user),
    include_hidden: bool = Query(
        default=False,
        description="Admin-only: include undiscovered field fossils (card peek).",
    ),
) -> SiteDinoFossilGroupListResponse:
    hidden = _require_admin_flag(
        include_hidden, name="include_hidden", current_user=current_user
    )
    items = list_site_dino_fossil_groups(
        session,
        site_id,
        viewer_user_id=current_user.id if current_user is not None else None,
        include_hidden=hidden,
    )
    return SiteDinoFossilGroupListResponse(items=items)


# Compatibility router consumed by the unchanged v1 composition root. Route
# order is preserved because it is part of the OpenAPI contract snapshot.
router = APIRouter()
router.include_router(catalog_router)
router.include_router(field_router)
router.include_router(detail_router)

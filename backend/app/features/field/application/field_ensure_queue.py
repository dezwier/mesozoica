"""Field-site ensure jobs on the shared lfd-jobs queue (see field_jobs)."""

from __future__ import annotations

from sqlmodel import Session

from app.core.database import engine
from app.features.field.application.field_generate import FieldSiteLazyConfig
from app.features.field.application.field_jobs import (
    KIND_ENSURE,
    STATUS_DONE,
    STATUS_FAILED,
    STATUS_PENDING,
    STATUS_RUNNING,
    EnsureJobView,
    count_running,
    enqueue_job,
    get_job,
)
from app.features.field.application.field_site_logging import normalize_reason
from app.shared.geography import cell_indices, snap_to_cell_center

__all__ = [
    "STATUS_DONE",
    "STATUS_FAILED",
    "STATUS_PENDING",
    "STATUS_RUNNING",
    "cell_key",
    "count_running_jobs",
    "enqueue_field_site_ensure",
    "get_field_ensure_job",
    "schedule_field_site_ensure",
]


def cell_key(lat: float, lon: float, *, cell_size_m: float) -> str:
    """Stable ensure-job key for the density square containing ``(lat, lon)``."""
    ix, iy = cell_indices(lat, lon, cell_size_m=cell_size_m)
    return f"{ix}:{iy}:{int(cell_size_m)}"


def enqueue_field_site_ensure(
    session: Session,
    *,
    lat: float,
    lon: float,
    config: FieldSiteLazyConfig | None = None,
    reason: str | None = None,
) -> tuple[bool, int | None]:
    """Enqueue a worker job for density check and generation.

    Snaps to the server density square; ignores any client radius.
    Returns ``(accepted, job_id)``. ``accepted`` is False when the cell already
    has a pending/running job; ``job_id`` is then that job.
    """
    cfg = config or FieldSiteLazyConfig.from_game_config()
    cfg.validate()
    center_lat, center_lon = snap_to_cell_center(lat, lon, cell_size_m=cfg.cell_size_m)
    key = cell_key(center_lat, center_lon, cell_size_m=cfg.cell_size_m)
    accepted, job_id = enqueue_job(
        session.connection(),
        KIND_ENSURE,
        {
            "cell_key": key,
            "lat": center_lat,
            "lon": center_lon,
            "radius_km": cfg.cell_size_km,
            "reason": normalize_reason(reason),
        },
        subject=f"cell:{key}",
    )
    session.commit()
    return accepted, int(job_id)


def schedule_field_site_ensure(
    *,
    lat: float,
    lon: float,
    config: FieldSiteLazyConfig | None = None,
    reason: str | None = None,
) -> tuple[bool, int | None]:
    """API helper: open a session and enqueue a job."""
    with Session(engine) as session:
        return enqueue_field_site_ensure(session, lat=lat, lon=lon, config=config, reason=reason)


def count_running_jobs(session: Session) -> int:
    return count_running(session.connection(), KIND_ENSURE)


def get_field_ensure_job(session: Session, job_id: int) -> EnsureJobView | None:
    job = get_job(session.connection(), job_id, kind=KIND_ENSURE)
    return EnsureJobView.of(job) if job is not None else None

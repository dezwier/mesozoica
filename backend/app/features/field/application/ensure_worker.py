"""Always-on worker for field-site ensure and survey jobs.

The jobs are rows of the shared lfd-jobs queue (see field_jobs); the loop is its worker:
ensure jobs first, then surveys (each kind capped at its max running across workers), then
tool-session ticks. Jobs of a vanished worker go back to the queue after their lease.
"""

from __future__ import annotations

import logging
import os
import time

from lfd_jobs import Sweep, run_worker
from lfd_jobs.queue import Job, queue_step
from sqlmodel import Session

from app.core.database import engine, run_migrations
from app.features.field.application.field_coordinate_filter import (
    ensure_osm_coordinate_masks_on_disk,
    warm_coordinate_filter_cache,
)
from app.features.field.application.field_fossil_generate import (
    count_field_fossils_for_site,
    ensure_field_fossils_for_site,
)
from app.features.field.application.field_fossil_onboard import (
    award_surface_locate_to_site_discoverers,
)
from app.features.field.application.field_generate import (
    FieldSiteLazyConfig,
    ensure_field_sites_nearby,
)
from app.features.field.application.field_jobs import KIND_ENSURE, KIND_SURVEY, queue
from app.features.field.application.field_site_logging import log_field_event, normalize_reason
from app.features.field.application.field_survey_queue import mark_site_surveyed

POLL_INTERVAL_S = float(os.getenv("FIELD_ENSURE_POLL_INTERVAL_S", "5"))
MAX_CONCURRENT = int(os.getenv("FIELD_ENSURE_MAX_CONCURRENT", "2"))
MAX_CONCURRENT_SURVEY = int(os.getenv("FIELD_SURVEY_MAX_CONCURRENT", "2"))


def handle_ensure(job: Job) -> dict:
    payload = job.payload or {}
    lat, lon = float(payload["lat"]), float(payload["lon"])
    reason = normalize_reason(payload.get("reason"))
    # Always use server YAML density (square cell); never job/client radius.
    config = FieldSiteLazyConfig.from_game_config()
    started = time.monotonic()
    try:
        with Session(engine) as session:
            result = ensure_field_sites_nearby(session, lat=lat, lon=lon, config=config)
    except Exception as exc:
        log_field_event(
            "worker_failed", service="worker", reason=reason, lat=lat, lon=lon,
            radius_km=payload.get("radius_km"), cell=payload.get("cell_key"), job_id=job.id, error=str(exc)[:200],
        )
        raise
    log_field_event(
        "ensure_complete", service="worker", reason=reason, lat=lat, lon=lon,
        radius_km=payload.get("radius_km"), cell=payload.get("cell_key"), written=result.generated,
        total_in_radius=result.total_in_radius, skipped=result.generated == 0,
        elapsed_s=round(time.monotonic() - started, 1), job_id=job.id,
    )
    return {"generated": result.generated, "total_in_radius": result.total_in_radius}


def handle_survey(job: Job) -> dict:
    site_id = int((job.payload or {})["site_id"])
    started = time.monotonic()
    try:
        with Session(engine) as session:
            result = ensure_field_fossils_for_site(session, site_id=site_id)
            fossil_count = result.generated
            if result.skipped:
                fossil_count = count_field_fossils_for_site(session, site_id)
            award_surface_locate_to_site_discoverers(session, site_id=site_id)
            mark_site_surveyed(session, site_id, fossil_count)
    except Exception as exc:
        log_field_event(
            "survey_worker_failed", service="worker", site_id=site_id, job_id=job.id, error=str(exc)[:200],
        )
        raise
    log_field_event(
        "survey_complete", service="worker", site_id=site_id, written=fossil_count,
        skipped=result.skipped, elapsed_s=round(time.monotonic() - started, 1), job_id=job.id,
    )
    return {"fossil_count": fossil_count}


def _ensure_step():
    return queue_step(queue, {KIND_ENSURE: handle_ensure}, limits={KIND_ENSURE: MAX_CONCURRENT})


def _survey_step():
    return queue_step(queue, {KIND_SURVEY: handle_survey}, limits={KIND_SURVEY: MAX_CONCURRENT_SURVEY})


def process_one_ensure_job(*, worker_id: str | None = None) -> bool:
    return bool(_ensure_step()())


def process_one_survey_job(*, worker_id: str | None = None) -> bool:
    return bool(_survey_step()())


def process_tool_session_tick() -> bool:
    with Session(engine) as session:
        from app.features.tools.public import process_tool_session_tick as tick

        return tick(session)


def process_one_job(*, worker_id: str | None = None) -> bool:
    """Process one ensure, survey, or tool-session tick; prefer ensure then survey."""
    return process_one_ensure_job() or process_one_survey_job() or process_tool_session_tick()


def run_forever() -> None:
    log_field_event(
        "worker_start", service="worker", max_concurrent=MAX_CONCURRENT, poll_s=POLL_INTERVAL_S,
    )
    # Shared loop (learnfromdata shared/jobs): errors are logged, SIGTERM stops cleanly.
    run_worker(
        [_ensure_step(), _survey_step(), process_tool_session_tick],
        sweeps=[Sweep(60, queue.requeue_stale, "stale jobs"), Sweep(3600, queue.purge, "purge")],
        idle_seconds=POLL_INTERVAL_S,
        name="field_ensure_worker",
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    print("field_ensure_worker: starting", flush=True)
    run_migrations()
    print("field_ensure_worker: migrations complete", flush=True)
    try:
        ensure_osm_coordinate_masks_on_disk()
        print("field_ensure_worker: coordinate masks ready", flush=True)
        warm_coordinate_filter_cache()
    except RuntimeError as exc:
        logging.error("field_ensure_worker: %s", exc)
        raise SystemExit(1) from exc
    run_forever()


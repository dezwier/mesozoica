"""Field jobs on the shared lfd-jobs queue (learnfromdata shared/jobs/SPEC.md).

A job's execution state (status, result, error, attempts, lease) lives only on its `lfd_jobs`
row. Two kinds:

- `field_ensure`: check density and generate sites in one square cell. Subject `cell:<key>`;
  payload lat, lon, radius_km, cell_key, reason; result generated, total_in_radius.
- `field_survey`: generate the fossils of one field site. Subject `site:<id>`; payload site_id,
  user_id; result fossil_count. The site itself records that it was surveyed
  (`Site.survey_fossil_count`).

Ids are whole numbers (the app polls `/jobs/{int}`), from `field_job_id_seq` on Postgres.
The API speaks pending, running, done, failed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from lfd_jobs.queue import ACTIVE, Job, JobQueue
from sqlalchemy import Integer as SaInteger
from sqlalchemy import cast, func, select

from app.core.database import engine
from app.features.field.models.lfd_jobs import FIELD_JOB_ID_SEQ as JOB_ID_SEQ
from app.features.field.models.lfd_jobs import LfdJobs

KIND_ENSURE = "field_ensure"
KIND_SURVEY = "field_survey"
FIELD_KINDS = (KIND_ENSURE, KIND_SURVEY)

STATUS_PENDING = "pending"
STATUS_RUNNING = "running"
STATUS_DONE = "done"
STATUS_FAILED = "failed"
_PUBLIC = {"pending": STATUS_PENDING, "running": STATUS_RUNNING, "completed": STATUS_DONE,
           "failed": STATUS_FAILED, "cancelled": STATUS_FAILED}

# A job's lease: another worker may take it over after 30 minutes without progress.
queue = JobQueue(engine, lease_seconds=30 * 60, retry_delay_seconds=30, keep_days=7)
__all__ = ["LfdJobs", "queue"]


def public_status(job: Job) -> str:
    return _PUBLIC.get(job.status, job.status)


def next_job_id(conn: Any) -> str:
    """A new whole-number job id. Postgres: the sequence. SQLite (tests): max + 1."""
    if conn.dialect.name == "postgresql":
        return str(conn.execute(JOB_ID_SEQ.next_value()).scalar_one())
    t = queue.table
    top = conn.execute(select(func.max(cast(t.c.id, SaInteger))).where(t.c.kind.in_(FIELD_KINDS))).scalar()
    return str(int(top or 0) + 1)


def active_job(conn: Any, *, kind: str, subject: str) -> Optional[Job]:
    t = queue.table
    row = conn.execute(
        select(t).where(t.c.kind == kind, t.c.subject == subject, t.c.status.in_(ACTIVE))
        .order_by(t.c.created_at.desc()).limit(1)
    ).mappings().first()
    return Job.from_row(row) if row else None


def latest_job(conn: Any, *, kind: str, subject: str) -> Optional[Job]:
    t = queue.table
    row = conn.execute(
        select(t).where(t.c.kind == kind, t.c.subject == subject).order_by(t.c.created_at.desc()).limit(1)
    ).mappings().first()
    return Job.from_row(row) if row else None


def get_job(conn: Any, job_id: int | str, *, kind: str) -> Optional[Job]:
    t = queue.table
    row = conn.execute(select(t).where(t.c.id == str(job_id), t.c.kind == kind)).mappings().first()
    return Job.from_row(row) if row else None


def enqueue_job(conn: Any, kind: str, payload: dict, *, subject: str, owner: Optional[str] = None) -> tuple[bool, str]:
    """Queue a job unless one is active for the subject. Returns (accepted, job id)."""
    new_id = next_job_id(conn)
    job_id = queue.enqueue(kind, payload, subject=subject, owner=owner, dedupe_key=f"{kind}:{subject}",
                           job_id=new_id, conn=conn)
    return job_id == new_id, job_id


def count_running(conn: Any, kind: str) -> int:
    t = queue.table
    return int(conn.execute(select(func.count()).where(t.c.kind == kind, t.c.status == "running")).scalar_one())


@dataclass
class EnsureJobView:
    id: int
    status: str
    cell_key: str
    lat: float
    lon: float
    radius_km: float
    reason: Optional[str]
    generated_count: Optional[int]
    total_in_radius: Optional[int]
    error_message: Optional[str]

    @classmethod
    def of(cls, job: Job) -> "EnsureJobView":
        p = job.payload or {}
        r = job.result if isinstance(job.result, dict) else {}
        return cls(
            id=int(job.id), status=public_status(job), cell_key=p.get("cell_key", ""),
            lat=float(p.get("lat") or 0), lon=float(p.get("lon") or 0), radius_km=float(p.get("radius_km") or 0),
            reason=p.get("reason"), generated_count=r.get("generated"), total_in_radius=r.get("total_in_radius"),
            error_message=job.error,
        )


@dataclass
class SurveyJobView:
    id: Optional[int]
    site_id: int
    status: str
    fossil_count: Optional[int]
    error_message: Optional[str]
    initiated_by_user_id: Optional[int] = None

    @classmethod
    def of(cls, job: Job) -> "SurveyJobView":
        p = job.payload or {}
        r = job.result if isinstance(job.result, dict) else {}
        user = p.get("user_id")
        return cls(
            id=int(job.id), site_id=int(p["site_id"]), status=public_status(job),
            fossil_count=r.get("fossil_count"), error_message=job.error,
            initiated_by_user_id=int(user) if user is not None else None,
        )

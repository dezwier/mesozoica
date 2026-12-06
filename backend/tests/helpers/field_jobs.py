"""Read and settle field jobs (shared lfd_jobs rows) in tests."""

from __future__ import annotations

from sqlalchemy import select, update
from sqlmodel import Session

from app.features.field.application.field_jobs import (
    KIND_ENSURE,
    KIND_SURVEY,
    EnsureJobView,
    LfdJobs,
    SurveyJobView,
)
from lfd_jobs.queue import Job


def _jobs(session: Session, kind: str) -> list[Job]:
    rows = session.connection().execute(
        select(LfdJobs).where(LfdJobs.c.kind == kind).order_by(LfdJobs.c.created_at)
    ).mappings().all()
    return [Job.from_row(r) for r in rows]


def ensure_jobs(session: Session) -> list[EnsureJobView]:
    return [EnsureJobView.of(job) for job in _jobs(session, KIND_ENSURE)]


def survey_jobs(session: Session) -> list[SurveyJobView]:
    return [SurveyJobView.of(job) for job in _jobs(session, KIND_SURVEY)]


def finish_all(session: Session, kind: str = KIND_ENSURE) -> None:
    session.connection().execute(update(LfdJobs).where(LfdJobs.c.kind == kind).values(status="completed"))
    session.commit()

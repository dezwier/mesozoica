"""Field survey jobs on the shared lfd-jobs queue (lazy fossil generation per site).

The job row holds the work; the site records the outcome (`Site.survey_fossil_count`), so a
surveyed site stays surveyed after its job is purged.
"""

from __future__ import annotations

from sqlmodel import Session

from app.features.field.application.field_jobs import (
    KIND_SURVEY,
    STATUS_DONE,
    STATUS_FAILED,
    STATUS_PENDING,
    STATUS_RUNNING,
    SurveyJobView,
    active_job,
    count_running,
    enqueue_job,
    get_job,
    latest_job,
)
from app.features.sites.public import Site

__all__ = [
    "STATUS_DONE",
    "STATUS_FAILED",
    "STATUS_PENDING",
    "STATUS_RUNNING",
    "count_running_survey_jobs",
    "enqueue_field_survey",
    "get_field_survey_job",
    "mark_site_surveyed",
    "requeue_field_survey",
    "survey_state",
]


def _subject(site_id: int) -> str:
    return f"site:{site_id}"


def survey_state(session: Session, site_id: int) -> SurveyJobView | None:
    """The site's survey: its active job, else done (when the site was surveyed), else its
    latest job (failed), else None."""
    conn = session.connection()
    job = active_job(conn, kind=KIND_SURVEY, subject=_subject(site_id))
    if job is not None:
        return SurveyJobView.of(job)
    latest = latest_job(conn, kind=KIND_SURVEY, subject=_subject(site_id))
    site = session.get(Site, site_id)
    if site is not None and site.survey_fossil_count is not None:
        return SurveyJobView(
            id=int(latest.id) if latest is not None else None,
            site_id=site_id,
            status=STATUS_DONE,
            fossil_count=site.survey_fossil_count,
            error_message=None,
        )
    return SurveyJobView.of(latest) if latest is not None else None


def enqueue_field_survey(
    session: Session,
    *,
    site_id: int,
    user_id: int,
) -> tuple[bool, SurveyJobView]:
    """Enqueue or onboard a survey fossil-generation job for ``site_id``.

    Returns ``(accepted, job)``. ``accepted`` is False when the site already has
    a pending/running job or was surveyed (caller still gets that state for onboarding).
    A failed survey is queued again.
    """
    state = survey_state(session, site_id)
    if state is not None and state.status in (STATUS_PENDING, STATUS_RUNNING, STATUS_DONE):
        return False, state
    return requeue_field_survey(session, site_id=site_id, user_id=user_id)


def requeue_field_survey(session: Session, *, site_id: int, user_id: int) -> tuple[bool, SurveyJobView]:
    """Survey the site (again): forget an earlier outcome and queue a job."""
    site = session.get(Site, site_id)
    if site is not None and site.survey_fossil_count is not None:
        site.survey_fossil_count = None
        session.add(site)
        session.flush()
    accepted, job_id = enqueue_job(
        session.connection(),
        KIND_SURVEY,
        {"site_id": site_id, "user_id": user_id},
        subject=_subject(site_id),
        owner=str(user_id),
    )
    session.commit()
    job = get_job(session.connection(), job_id, kind=KIND_SURVEY)
    assert job is not None
    return accepted, SurveyJobView.of(job)


def mark_site_surveyed(session: Session, site_id: int, fossil_count: int) -> None:
    site = session.get(Site, site_id)
    if site is None:
        return
    site.survey_fossil_count = fossil_count
    session.add(site)
    session.commit()


def count_running_survey_jobs(session: Session) -> int:
    return count_running(session.connection(), KIND_SURVEY)


def get_field_survey_job(session: Session, job_id: int) -> SurveyJobView | None:
    job = get_job(session.connection(), job_id, kind=KIND_SURVEY)
    if job is None:
        return None
    view = SurveyJobView.of(job)
    if view.status == STATUS_DONE and view.fossil_count is None:
        site = session.get(Site, view.site_id)
        view.fossil_count = site.survey_fossil_count if site is not None else None
    return view

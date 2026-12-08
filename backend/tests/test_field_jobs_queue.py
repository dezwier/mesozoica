"""Field jobs on the shared lfd-jobs queue: whole-number ids, the site keeps its survey outcome,
and each kind stays under its running cap."""

from datetime import timedelta

from sqlmodel import Session

from app.features.field.application import ensure_worker as worker
from app.features.field.application.field_jobs import KIND_ENSURE, KIND_SURVEY, queue
from app.features.field.application.field_survey_queue import (
    STATUS_DONE,
    STATUS_PENDING,
    enqueue_field_survey,
    mark_site_surveyed,
)
from app.features.sites.models.site import Site
from app.shared.data_sources import DATA_SOURCE_FIELD
from tests.helpers.field_jobs import survey_jobs


def _site(session: Session, site_id: int) -> Site:
    site = Site(site_id=site_id, data_source=DATA_SOURCE_FIELD)
    session.add(site)
    session.commit()
    return site


def test_job_ids_are_whole_numbers_that_count_up(session: Session):
    _site(session, 1_000_000_901)
    _site(session, 1_000_000_902)
    _, first = enqueue_field_survey(session, site_id=1_000_000_901, user_id=1)
    _, second = enqueue_field_survey(session, site_id=1_000_000_902, user_id=1)
    assert isinstance(first.id, int)
    assert second.id == first.id + 1


def test_surveyed_site_stays_surveyed_after_its_job_is_purged(session: Session):
    _site(session, 1_000_000_903)
    accepted, job = enqueue_field_survey(session, site_id=1_000_000_903, user_id=7)
    assert accepted and job.status == STATUS_PENDING

    claimed = queue.claim(kinds=[KIND_SURVEY])
    mark_site_surveyed(session, 1_000_000_903, 5)
    queue.complete(claimed, {"fossil_count": 5})
    assert queue.purge(older_than=timedelta(seconds=-1)) == 1
    assert survey_jobs(session) == []

    accepted, state = enqueue_field_survey(session, site_id=1_000_000_903, user_id=8)
    assert accepted is False  # not surveyed twice
    assert state.status == STATUS_DONE
    assert state.fossil_count == 5


def test_running_cap_per_kind(session: Session, monkeypatch):
    monkeypatch.setattr(worker, "MAX_CONCURRENT", 1)
    for n in range(2):
        queue.enqueue(KIND_ENSURE, {"lat": 0, "lon": 0}, subject=f"cell:{n}", job_id=str(900 + n))
    held = queue.claim(kinds=[KIND_ENSURE])
    assert held is not None
    ran = []
    monkeypatch.setattr(worker, "handle_ensure", lambda job: ran.append(job.id))
    assert worker.ensure_step()() is False  # one running already: the cap holds
    assert ran == []

"""Field ensure and survey jobs move to the shared lfd_jobs queue

field_ensure_job and field_survey_job held execution state. That now lives only on lfd_jobs
rows (kinds field_ensure, field_survey; learnfromdata shared/jobs/SPEC.md). The outcome of a
survey is site data, so it moves to site.survey_fossil_count (null = not surveyed).

Job ids stay whole numbers (the app polls /jobs/{int}): field_job_id_seq continues after the
highest old id. Open jobs and jobs finished in the last day are copied with their ids
(running ones go back to pending); both tables are dropped.

Revision ID: d4n5o6p7q8r9
Revises: c3m4n5o6p7q8
"""

from typing import Sequence, Union

import sqlalchemy as sa
from lfd_jobs.queue import jobs_table

from alembic import op

revision: str = "d4n5o6p7q8r9"
down_revision: Union[str, None] = "c3m4n5o6p7q8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_STATUS = "CASE {s} WHEN 'done' THEN 'completed' WHEN 'failed' THEN 'failed' ELSE 'pending' END"
_KEEP = "{s} IN ('pending', 'running') OR COALESCE(finished_at, created_at) > now() - interval '1 day'"


def upgrade() -> None:
    bind = op.get_bind()
    op.execute("SET LOCAL TIME ZONE 'UTC'")  # the old timestamps are UTC without a zone
    jobs_table(sa.MetaData()).create(bind, checkfirst=True)
    op.add_column("site", sa.Column("survey_fossil_count", sa.Integer(), nullable=True))
    op.execute(
        """
        UPDATE site s SET survey_fossil_count = j.fossil_count
        FROM field_survey_job j
        WHERE j.site_id = s.site_id AND j.status = 'done' AND j.fossil_count IS NOT NULL
        """
    )

    top = bind.execute(
        sa.text("SELECT GREATEST((SELECT MAX(id) FROM field_ensure_job), (SELECT MAX(id) FROM field_survey_job))")
    ).scalar()
    op.execute(f"CREATE SEQUENCE IF NOT EXISTS field_job_id_seq START WITH {int(top or 0) + 1}")

    op.execute(
        f"""
        INSERT INTO lfd_jobs (
            id, queue, kind, subject, payload, result, status, error, priority, dedupe_key, attempts,
            max_attempts, cancel_requested, run_after, created_at, updated_at, started_at, finished_at
        )
        SELECT
            id::text, 'default', 'field_ensure', 'cell:' || cell_key,
            json_build_object('cell_key', cell_key, 'lat', lat, 'lon', lon, 'radius_km', radius_km,
                              'reason', reason),
            CASE WHEN status = 'done'
                 THEN json_build_object('generated', generated_count, 'total_in_radius', total_in_radius) END,
            {_STATUS.format(s="status")}, error_message, 0,
            CASE WHEN status IN ('pending', 'running') THEN 'field_ensure:cell:' || cell_key END,
            0, 1, false, now(), created_at, now(), started_at, finished_at
        FROM field_ensure_job
        WHERE {_KEEP.format(s="status")}
        """
    )
    op.execute(
        f"""
        INSERT INTO lfd_jobs (
            id, queue, kind, subject, owner, payload, result, status, error, priority, dedupe_key,
            attempts, max_attempts, cancel_requested, run_after, created_at, updated_at, started_at,
            finished_at
        )
        SELECT
            CASE WHEN EXISTS (SELECT 1 FROM lfd_jobs l WHERE l.id = j.id::text)
                 THEN nextval('field_job_id_seq')::text ELSE j.id::text END,
            'default', 'field_survey', 'site:' || j.site_id, j.initiated_by_user_id::text,
            json_build_object('site_id', j.site_id, 'user_id', j.initiated_by_user_id),
            CASE WHEN j.status = 'done' THEN json_build_object('fossil_count', j.fossil_count) END,
            {_STATUS.format(s="j.status")}, j.error_message, 0,
            CASE WHEN j.status IN ('pending', 'running') THEN 'field_survey:site:' || j.site_id END,
            0, 1, false, now(), j.created_at, now(), j.started_at, j.finished_at
        FROM field_survey_job j
        WHERE {_KEEP.format(s="j.status")}
        """
    )
    op.drop_table("field_ensure_job")
    op.drop_table("field_survey_job")


def downgrade() -> None:
    op.execute("SET LOCAL TIME ZONE 'UTC'")
    op.create_table(
        "field_ensure_job",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("cell_key", sa.String(64), nullable=False, unique=True, index=True),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lon", sa.Float(), nullable=False),
        sa.Column("radius_km", sa.Float(), nullable=False),
        sa.Column("missing_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("generated_count", sa.Integer()),
        sa.Column("total_in_radius", sa.Integer()),
        sa.Column("reason", sa.String(32)),
        sa.Column("status", sa.String(16), nullable=False, index=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("worker_id", sa.String(64)),
        sa.Column("error_message", sa.String(2000)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_field_ensure_job_status_created_at", "field_ensure_job", ["status", "created_at"])
    op.create_table(
        "field_survey_job",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("site_id", sa.Integer(), nullable=False, unique=True, index=True),
        sa.Column("initiated_by_user_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, index=True),
        sa.Column("fossil_count", sa.Integer()),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("worker_id", sa.String(64)),
        sa.Column("error_message", sa.String(2000)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
    )
    status = "CASE status WHEN 'completed' THEN 'done' WHEN 'running' THEN 'pending' WHEN 'pending' THEN 'pending' ELSE 'failed' END"
    op.execute(
        f"""
        INSERT INTO field_ensure_job (id, cell_key, lat, lon, radius_km, generated_count, total_in_radius, reason,
            status, error_message, created_at, started_at, finished_at)
        SELECT DISTINCT ON (payload->>'cell_key') id::int, payload->>'cell_key', (payload->>'lat')::float,
            (payload->>'lon')::float, (payload->>'radius_km')::float, (result->>'generated')::int,
            (result->>'total_in_radius')::int, payload->>'reason', {status}, error, created_at, started_at,
            finished_at
        FROM lfd_jobs WHERE kind = 'field_ensure'
        ORDER BY payload->>'cell_key', created_at DESC
        """
    )
    # Surveyed sites first (their count), then open or failed survey jobs.
    op.execute(
        """
        INSERT INTO field_survey_job (id, site_id, initiated_by_user_id, status, fossil_count, created_at, finished_at)
        SELECT nextval('field_job_id_seq'), site_id, 0, 'done', survey_fossil_count, now(), now()
        FROM site WHERE survey_fossil_count IS NOT NULL
        """
    )
    op.execute(
        f"""
        INSERT INTO field_survey_job (id, site_id, initiated_by_user_id, status, fossil_count, error_message,
            created_at, started_at, finished_at)
        SELECT DISTINCT ON ((payload->>'site_id')::int) id::int, (payload->>'site_id')::int,
            COALESCE((payload->>'user_id')::int, 0), {status}, (result->>'fossil_count')::int, error,
            created_at, started_at, finished_at
        FROM lfd_jobs l WHERE kind = 'field_survey'
          AND NOT EXISTS (SELECT 1 FROM field_survey_job f WHERE f.site_id = (l.payload->>'site_id')::int)
        ORDER BY (payload->>'site_id')::int, created_at DESC
        """
    )
    op.execute(
        "SELECT setval('field_ensure_job_id_seq', GREATEST((SELECT COALESCE(MAX(id), 0) FROM field_ensure_job), 1))"
    )
    op.execute(
        "SELECT setval('field_survey_job_id_seq', GREATEST((SELECT COALESCE(MAX(id), 0) FROM field_survey_job), 1))"
    )
    op.drop_column("site", "survey_fossil_count")
    op.execute("DROP SEQUENCE IF EXISTS field_job_id_seq")
    jobs_table(sa.MetaData()).drop(op.get_bind(), checkfirst=True)

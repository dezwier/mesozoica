"""Run history of scheduled jobs (learnfromdata shared/jobs/SPEC.md).

Revision ID: c3m4n5o6p7q8
Revises: b2l3l4m5u6s7
Create Date: 2026-12-05 18:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from lfd_jobs.runlog import runs_table

from alembic import op

revision: str = "c3m4n5o6p7q8"
down_revision: Union[str, None] = "b2l3l4m5u6s7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    runs_table(sa.MetaData()).create(op.get_bind(), checkfirst=True)


def downgrade() -> None:
    op.drop_table("lfd_job_runs")

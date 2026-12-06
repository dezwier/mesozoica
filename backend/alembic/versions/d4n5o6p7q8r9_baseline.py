"""Baseline: the whole schema as of the squash of the earlier migrations.

The revision keeps the id of the last squashed migration, so databases already at that
revision need nothing. New databases get baseline_schema.sql. The squashed migrations are
in git history.

Revision ID: d4n5o6p7q8r9
Revises:
"""

from pathlib import Path

from alembic import op

revision = "d4n5o6p7q8r9"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    sql = (Path(__file__).with_name("baseline_schema.sql")).read_text()
    op.get_bind().exec_driver_sql(sql)


def downgrade() -> None:
    raise NotImplementedError("The baseline cannot be downgraded.")

"""lfd_cron_settings: scheduled-job settings edited in the shared admin (lfd-jobs 0.4).

Revision ID: e5f6a7b8c9d0
Revises: d4n5o6p7q8r9
"""

from lfd_jobs.settings import cron_settings_table
from sqlalchemy import MetaData

from alembic import op

revision = "e5f6a7b8c9d0"
down_revision = "d4n5o6p7q8r9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    cron_settings_table(MetaData()).create(op.get_bind(), checkfirst=True)


def downgrade() -> None:
    cron_settings_table(MetaData()).drop(op.get_bind(), checkfirst=True)

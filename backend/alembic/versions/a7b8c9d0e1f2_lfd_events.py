"""lfd_events: usage events for the shared admin's Analytics page (lfd-analytics).

Revision ID: a7b8c9d0e1f2
Revises: f6a7b8c9d0e1
"""

import sqlalchemy as sa
from lfd_analytics import analytics_tables

from alembic import op

revision = "a7b8c9d0e1f2"
down_revision = "f6a7b8c9d0e1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    analytics_tables(sa.MetaData()).create(op.get_bind(), checkfirst=True)


def downgrade() -> None:
    op.drop_table("lfd_events")

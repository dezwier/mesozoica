"""lfd_config: settings edited on the shared admin's Config page (lfd-config).

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
"""

from lfd_config import config_tables
from sqlalchemy import MetaData

from alembic import op

revision = "f6a7b8c9d0e1"
down_revision = "e5f6a7b8c9d0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for table in config_tables(MetaData()):
        table.create(op.get_bind(), checkfirst=True)


def downgrade() -> None:
    for table in reversed(config_tables(MetaData())):
        table.drop(op.get_bind(), checkfirst=True)

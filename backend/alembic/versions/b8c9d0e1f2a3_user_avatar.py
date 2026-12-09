"""user.avatar: one of the shared avatars instead of an uploaded photo (lfd-account SPEC, Avatars).

Drops user.image_url (uploaded or Google profile photos). Users start on their fallback avatar.

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2
"""

import sqlalchemy as sa

from alembic import op

revision = "b8c9d0e1f2a3"
down_revision = "a7b8c9d0e1f2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("user") as batch:
        batch.add_column(sa.Column("avatar", sa.String(length=8), nullable=True))
        batch.drop_column("image_url")


def downgrade() -> None:
    with op.batch_alter_table("user") as batch:
        batch.add_column(sa.Column("image_url", sa.String(length=2048), nullable=True))
        batch.drop_column("avatar")

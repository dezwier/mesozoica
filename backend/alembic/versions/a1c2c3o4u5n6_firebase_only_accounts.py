"""Firebase is the only credential store: drop password hashes, unlink markers
and the user_auth_identity table (shared account spec, learnfromdata).

Revision ID: a1c2c3o4u5n6
Revises: w2x3y4z5a6b7
Create Date: 2026-12-04 12:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "a1c2c3o4u5n6"
down_revision: Union[str, None] = "w2x3y4z5a6b7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_table("user_auth_identity")
    with op.batch_alter_table("user") as batch:
        batch.drop_column("password")
        batch.drop_column("unlinked_firebase_providers")


def downgrade() -> None:
    with op.batch_alter_table("user") as batch:
        batch.add_column(sa.Column("unlinked_firebase_providers", sa.String(length=255), nullable=True))
        batch.add_column(sa.Column("password", sa.String(length=128), nullable=True))
    op.create_table(
        "user_auth_identity",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id"), nullable=False, index=True),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("provider_user_id", sa.String(length=255), nullable=False, index=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("provider", "provider_user_id", name="uq_user_auth_identity_provider_provider_user_id"),
    )

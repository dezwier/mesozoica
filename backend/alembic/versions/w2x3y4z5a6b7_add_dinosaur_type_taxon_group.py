"""Add catalog group and source category on dinosaur_type.

Revision ID: w2x3y4z5a6b7
Revises: v1w2x3y4z5a6
Create Date: 2026-11-28 22:10:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "w2x3y4z5a6b7"
down_revision: Union[str, None] = "v1w2x3y4z5a6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "dinosaur_type",
        sa.Column(
            "taxon_group",
            sa.String(length=64),
            nullable=False,
            server_default=sa.text("'dinosaur'"),
        ),
    )
    op.add_column(
        "dinosaur_type",
        sa.Column("source_category", sa.String(length=255), nullable=True),
    )
    op.create_index(
        "ix_dinosaur_type_taxon_group",
        "dinosaur_type",
        ["taxon_group"],
    )


def downgrade() -> None:
    op.drop_index("ix_dinosaur_type_taxon_group", table_name="dinosaur_type")
    op.drop_column("dinosaur_type", "source_category")
    op.drop_column("dinosaur_type", "taxon_group")

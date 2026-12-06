"""lfd_llm_usage: one row per OpenAI call (learnfromdata shared/llm/SPEC.md).

Revision ID: b2l3l4m5u6s7
Revises: a1c2c3o4u5n6
Create Date: 2026-12-04 18:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from lfd_llm import usage_table

from alembic import op

revision: str = "b2l3l4m5u6s7"
down_revision: Union[str, None] = "a1c2c3o4u5n6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    usage_table(sa.MetaData()).create(op.get_bind(), checkfirst=True)


def downgrade() -> None:
    op.drop_table("lfd_llm_usage")

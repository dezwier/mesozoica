"""Flatten dinosaur_type_revision into dinosaur_type; drop revision history.

Revision ID: v1w2x3y4z5a6
Revises: u0v1w2x3y4z5
Create Date: 2026-11-28 18:30:00.000000
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "v1w2x3y4z5a6"
down_revision: Union[str, None] = "u0v1w2x3y4z5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Bundled curated_version_meta/dinosaurs/*/meta.yaml run_dates.
_ORIGINAL = "Original"
_SUMMER_26 = "Summer 26"
_SUMMER_26_RUN_DATE = "2026-07-29T16:33:12.017834+00:00"


def upgrade() -> None:
    op.add_column(
        "dinosaur_type",
        sa.Column("wikipedia_revision_id", sa.Integer(), nullable=True),
    )
    op.create_index(
        "ix_dinosaur_type_wikipedia_revision_id",
        "dinosaur_type",
        ["wikipedia_revision_id"],
    )
    op.add_column(
        "dinosaur_type",
        sa.Column("article_date", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "dinosaur_type",
        sa.Column("content_hash", sa.String(length=64), nullable=True),
    )
    op.create_index(
        "ix_dinosaur_type_content_hash",
        "dinosaur_type",
        ["content_hash"],
    )
    op.add_column("dinosaur_type", sa.Column("birth", sa.Float(), nullable=True))
    op.add_column("dinosaur_type", sa.Column("death", sa.Float(), nullable=True))
    op.add_column(
        "dinosaur_type",
        sa.Column("period", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "dinosaur_type",
        sa.Column(
            "cladogram",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'{}'::json"),
        ),
    )
    op.add_column(
        "dinosaur_type",
        sa.Column("diet_type", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "dinosaur_type",
        sa.Column("long_description", sa.Text(), nullable=True),
    )
    op.add_column("dinosaur_type", sa.Column("article", sa.Text(), nullable=True))
    op.add_column(
        "dinosaur_type",
        sa.Column("length", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "dinosaur_type",
        sa.Column("mass", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "dinosaur_type",
        sa.Column("location", sa.String(length=512), nullable=True),
    )
    op.add_column(
        "dinosaur_type",
        sa.Column("short_description", sa.Text(), nullable=True),
    )
    op.add_column(
        "dinosaur_type",
        sa.Column(
            "llm_enriched",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.create_index(
        "ix_dinosaur_type_llm_enriched",
        "dinosaur_type",
        ["llm_enriched"],
    )
    op.add_column(
        "dinosaur_type",
        sa.Column("llm_enriched_at", sa.DateTime(timezone=True), nullable=True),
    )

    # 1) Wiki/parsed content from current revision (or newest if current missing).
    op.execute(
        sa.text(
            """
            UPDATE dinosaur_type dt
            SET
                wikipedia_revision_id = r.wikipedia_revision_id,
                article_date = r.article_date,
                content_hash = r.content_hash,
                birth = r.birth,
                death = r.death,
                period = r.period,
                cladogram = r.cladogram,
                diet_type = r.diet_type,
                long_description = r.long_description,
                article = r.article
            FROM dinosaur_type_revision r
            WHERE r.id = dt.current_revision_id
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE dinosaur_type dt
            SET
                wikipedia_revision_id = r.wikipedia_revision_id,
                article_date = r.article_date,
                content_hash = r.content_hash,
                birth = r.birth,
                death = r.death,
                period = r.period,
                cladogram = r.cladogram,
                diet_type = r.diet_type,
                long_description = r.long_description,
                article = r.article
            FROM (
                SELECT DISTINCT ON (dinosaur_type_id)
                    *
                FROM dinosaur_type_revision
                ORDER BY
                    dinosaur_type_id,
                    article_date DESC NULLS LAST,
                    created_at DESC,
                    id DESC
            ) r
            WHERE r.dinosaur_type_id = dt.id
              AND dt.content_hash IS NULL
            """
        )
    )
    # 2) LLM enrichment from the newest enriched revision (may be older than current).
    #    Also copy diet_type from that revision when present (LLM may overwrite wiki diet).
    op.execute(
        sa.text(
            """
            UPDATE dinosaur_type dt
            SET
                length = r.length,
                mass = r.mass,
                location = r.location,
                short_description = r.short_description,
                diet_type = COALESCE(NULLIF(r.diet_type, ''), dt.diet_type),
                llm_enriched = true,
                llm_enriched_at = r.created_at
            FROM (
                SELECT DISTINCT ON (dinosaur_type_id)
                    *
                FROM dinosaur_type_revision
                WHERE llm_enriched = true
                ORDER BY
                    dinosaur_type_id,
                    article_date DESC NULLS LAST,
                    created_at DESC,
                    id DESC
            ) r
            WHERE r.dinosaur_type_id = dt.id
            """
        )
    )

    op.drop_constraint(
        "fk_dinosaur_dinosaur_type_revision_id",
        "dinosaur",
        type_="foreignkey",
    )
    op.drop_index(
        "ix_dinosaur_dinosaur_type_revision_id",
        table_name="dinosaur",
    )
    op.drop_column("dinosaur", "dinosaur_type_revision_id")

    op.drop_constraint(
        "fk_dinosaur_type_current_revision_id",
        "dinosaur_type",
        type_="foreignkey",
    )
    op.drop_index(
        "ix_dinosaur_type_current_revision_id",
        table_name="dinosaur_type",
    )
    op.drop_column("dinosaur_type", "current_revision_id")

    op.drop_table("dinosaur_type_revision")

    # Newest folder with run_date <= created_at (bundled metas).
    op.execute(
        sa.text(
            """
            UPDATE dinosaur
            SET version = :summer
            WHERE created_at IS NOT NULL
              AND created_at >= CAST(:run_date AS timestamptz)
            """
        ).bindparams(
            summer=_SUMMER_26,
            run_date=_SUMMER_26_RUN_DATE,
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE dinosaur
            SET version = :original
            WHERE created_at IS NULL
               OR created_at < CAST(:run_date AS timestamptz)
            """
        ).bindparams(
            original=_ORIGINAL,
            run_date=_SUMMER_26_RUN_DATE,
        )
    )


def downgrade() -> None:
    raise NotImplementedError(
        "Downgrade from flattened dinosaur_type is not supported "
        "(revision history was discarded)."
    )

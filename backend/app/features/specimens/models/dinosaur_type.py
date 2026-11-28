"""Dinosaur catalog genus identity + latest Wikipedia/LLM content. Owned by specimens."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import Column, DateTime, JSON, Text, text
from sqlmodel import Field, SQLModel


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class DinosaurType(SQLModel, table=True):
    """Wikipedia-sourced catalog genus (one row per genus, latest wiki only)."""

    __tablename__ = "dinosaur_type"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, max_length=255)
    # Registry group that owns this genus (dinosaur, mammal, bird, ...).
    taxon_group: str = Field(default="dinosaur", max_length=64, index=True)
    # Wikipedia category title that admitted the page.
    source_category: Optional[str] = Field(default=None, max_length=255)
    wikipedia_page_id: int = Field(unique=True, index=True)
    wikipedia_title: str = Field(unique=True, max_length=255)
    insert_date: datetime = Field(default_factory=_utc_now)
    fossils_insert_time: Optional[datetime] = Field(
        default=None,
        description="Last time PBDB fossil occurrences were retrieved for this genus",
    )
    main_image_url: Optional[str] = Field(default=None, max_length=2048)

    wikipedia_revision_id: Optional[int] = Field(default=None, index=True)
    article_date: Optional[datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )
    content_hash: Optional[str] = Field(default=None, max_length=64, index=True)

    birth: Optional[float] = Field(default=None, description="Earliest appearance in Ma")
    death: Optional[float] = Field(default=None, description="Latest extinction in Ma")
    period: Optional[str] = Field(default=None, max_length=255)
    cladogram: dict[str, Any] = Field(
        default_factory=dict, sa_column=Column(JSON, nullable=False)
    )
    diet_type: Optional[str] = Field(default=None, max_length=64)
    long_description: Optional[str] = Field(default=None, sa_column=Column(Text))
    article: Optional[str] = Field(default=None, sa_column=Column(Text))

    length: Optional[str] = Field(default=None, max_length=128)
    mass: Optional[str] = Field(default=None, max_length=128)
    location: Optional[str] = Field(default=None, max_length=512)
    short_description: Optional[str] = Field(default=None, sa_column=Column(Text))
    llm_enriched: bool = Field(default=False, index=True)
    llm_enriched_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )

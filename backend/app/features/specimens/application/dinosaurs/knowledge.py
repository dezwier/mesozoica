"""Small public projection used by the knowledge acquisition jobs."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func
from sqlmodel import Session, col, select

from app.features.specimens.models.dinosaur_type import DinosaurType


@dataclass(frozen=True)
class DinosaurKnowledgeSubject:
    id: int
    name: str
    wikipedia_title: str


@dataclass(frozen=True)
class DinosaurWikipediaArticle:
    """Latest Wikipedia article payload for RAG acquisition."""

    dinosaur_type_id: int
    wikipedia_title: str
    wikipedia_page_id: int
    revision_db_id: int
    wikipedia_revision_id: int | None
    article_date: datetime | None
    content_hash: str
    article: str


def list_dinosaur_knowledge_subjects(
    session: Session, *, names: list[str] | None = None
) -> list[DinosaurKnowledgeSubject]:
    statement = select(DinosaurType).order_by(col(DinosaurType.name))
    if names:
        normalized = [name.strip().casefold() for name in names if name.strip()]
        statement = statement.where(func.lower(DinosaurType.wikipedia_title).in_(normalized))
    rows = session.exec(statement).all()
    return [
        DinosaurKnowledgeSubject(
            id=int(row.id), name=row.name, wikipedia_title=row.wikipedia_title
        )
        for row in rows
        if row.id is not None
    ]


def get_latest_dinosaur_wikipedia_article(
    session: Session, *, dinosaur_type_id: int
) -> DinosaurWikipediaArticle | None:
    """Return stored Wikipedia article text for a dinosaur type, if any."""
    dino_type = session.get(DinosaurType, dinosaur_type_id)
    if dino_type is None or dino_type.id is None:
        return None
    if not (dino_type.article or "").strip():
        return None
    if not dino_type.content_hash:
        return None

    type_id = int(dino_type.id)
    return DinosaurWikipediaArticle(
        dinosaur_type_id=type_id,
        wikipedia_title=dino_type.wikipedia_title,
        wikipedia_page_id=int(dino_type.wikipedia_page_id),
        revision_db_id=type_id,
        wikipedia_revision_id=dino_type.wikipedia_revision_id,
        article_date=dino_type.article_date,
        content_hash=str(dino_type.content_hash),
        article=str(dino_type.article),
    )

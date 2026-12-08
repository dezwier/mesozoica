"""Read access to the normalized knowledge tables (the field assistant lists sources)."""

from __future__ import annotations

from typing import Any

from mesozoica_ai.common.models import Document


class SqlModelKnowledgeRepository:
    """SQLModel-backed reader parameterized by the three table classes."""

    def __init__(
        self,
        session: Any,
        *,
        source_model: type[Any],
        doc_model: type[Any],
        chunk_model: type[Any],
    ) -> None:
        self.session = session
        self.source_model = source_model
        self.doc_model = doc_model
        self.chunk_model = chunk_model

    def list_documents(self, source_row: Any) -> list[Document]:
        from sqlmodel import col, select

        rows = list(
            self.session.exec(
                select(self.doc_model)
                .where(self.doc_model.source_id == source_row.id)
                .order_by(col(self.doc_model.id))
            ).all()
        )
        return [_doc_row_to_document(row) for row in rows]


def _doc_row_to_document(row: Any) -> Document:
    metadata = {
        "source": row.doc_source,
        "source_id": row.provenance_source_id,
        "title": row.title,
        "section": row.section,
        "section_path": list(row.section_path or []),
        "section_depth": row.section_depth,
        "section_ordinal": row.section_ordinal,
        "source_url": row.source_url,
        "published_at": row.published_at,
        "updated_at": row.updated_at_source,
        "namespace": row.namespace,
        "subject_id": row.subject_id,
        **(row.extra_metadata or {}),
    }
    return Document(id=row.document_id, text=row.text, metadata=metadata)

"""Chunk, sync, and retrieve Azure AI Search knowledge (implemented in api.py and batch.py)."""

from __future__ import annotations

from mesozoica_ai.common.models import (
    EmbeddedChunk,
    EvidencePolicy,
    IndexResult,
    KnowledgeChunk,
    PrepareEmbeddingsResult,
    RetrievalMode,
    RetrievalResult,
    RetrievedChunk,
    SyncResult,
)

from .api import (
    azure_knowledge_overview,
    chunk_documents,
    embed_chunks,
    embed_query,
    ensure_index,
    index_chunks,
    pipeline_fingerprint,
    prepare_embeddings,
    recreate_index,
    retrieve_chunks,
    sync_documents,
    sync_embedded_chunks,
)
from .batch import (
    embed_knowledge,
    index_knowledge,
    ingest_knowledge,
    list_knowledge_rows,
    require_full_recreate_scope,
)

__all__ = [
    "EmbeddedChunk",
    "EvidencePolicy",
    "IndexResult",
    "KnowledgeChunk",
    "PrepareEmbeddingsResult",
    "RetrievalMode",
    "RetrievalResult",
    "RetrievedChunk",
    "SyncResult",
    "azure_knowledge_overview",
    "chunk_documents",
    "embed_chunks",
    "embed_knowledge",
    "embed_query",
    "ensure_index",
    "index_chunks",
    "index_knowledge",
    "ingest_knowledge",
    "list_knowledge_rows",
    "pipeline_fingerprint",
    "prepare_embeddings",
    "recreate_index",
    "require_full_recreate_scope",
    "retrieve_chunks",
    "sync_documents",
    "sync_embedded_chunks",
]

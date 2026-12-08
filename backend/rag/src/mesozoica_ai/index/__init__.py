"""Chunk, sync, and retrieve Azure AI Search knowledge (implemented in api.py)."""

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
    "chunk_documents",
    "embed_chunks",
    "embed_query",
    "ensure_index",
    "index_chunks",
    "pipeline_fingerprint",
    "prepare_embeddings",
    "recreate_index",
    "retrieve_chunks",
    "sync_documents",
    "sync_embedded_chunks",
]

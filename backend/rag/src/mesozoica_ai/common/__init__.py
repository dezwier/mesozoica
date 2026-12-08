"""Shared config, models, tokens, and errors."""

from mesozoica_ai.common.batch import DEFAULT_NAMESPACE, DEFAULT_SUBJECT_KIND
from mesozoica_ai.common.config import AiConfig
from mesozoica_ai.common.errors import (
    BatchWriteError,
    CitationError,
    ConfigurationError,
    EmbeddingProviderError,
    IndexCompatibilityError,
    InsufficientEvidenceError,
    StructuredOutputError,
)
from mesozoica_ai.common.knowledge_repo import SqlModelKnowledgeRepository
from mesozoica_ai.common.metadata import SourceMetadata
from mesozoica_ai.common.models import (
    Chunk,
    CitedOutput,
    Document,
    EmbeddedChunk,
    Evidence,
    EvidencePolicy,
    IndexResult,
    KnowledgeChunk,
    KnowledgeDocument,
    PrepareEmbeddingsResult,
    RetrievalMode,
    RetrievalResult,
    RetrievedChunk,
    SourceDocument,
    SyncResult,
)
from mesozoica_ai.common.tokens import Encoding, TokenCounter, TokenizerError, load_encoding

__all__ = [
    "AiConfig",
    "BatchWriteError",
    "Chunk",
    "CitationError",
    "CitedOutput",
    "ConfigurationError",
    "DEFAULT_NAMESPACE",
    "DEFAULT_SUBJECT_KIND",
    "Document",
    "EmbeddedChunk",
    "EmbeddingProviderError",
    "Encoding",
    "Evidence",
    "EvidencePolicy",
    "IndexCompatibilityError",
    "IndexResult",
    "InsufficientEvidenceError",
    "KnowledgeChunk",
    "KnowledgeDocument",
    "PrepareEmbeddingsResult",
    "RetrievalMode",
    "RetrievalResult",
    "RetrievedChunk",
    "SourceDocument",
    "SourceMetadata",
    "SqlModelKnowledgeRepository",
    "StructuredOutputError",
    "SyncResult",
    "TokenCounter",
    "TokenizerError",
    "load_encoding",
]

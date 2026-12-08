"""Typed failures for the RAG toolkit."""


class AiError(Exception):
    """Base class for expected toolkit failures."""


class ConfigurationError(AiError, ValueError):
    """Raised when settings are invalid."""


class IndexCompatibilityError(AiError):
    """Raised when an existing Azure Search index is unsafe to use."""


class BatchWriteError(AiError):
    """Raised after retryable batch writes are exhausted."""

    def __init__(
        self,
        operation: str,
        failed_keys: list[str],
        *,
        reason: str | None = None,
    ) -> None:
        self.operation = operation
        self.failed_keys = failed_keys
        self.reason = reason
        key_preview = ", ".join(failed_keys[:8])
        if len(failed_keys) > 8:
            key_preview = f"{key_preview}, … (+{len(failed_keys) - 8} more)"
        detail = f"{operation} failed for {len(failed_keys)} key(s): {key_preview}"
        if reason:
            detail = f"{detail} — {reason}"
        super().__init__(detail)


class InsufficientEvidenceError(AiError):
    """Raised when retrieval or prompting cannot satisfy evidence requirements."""


class StructuredOutputError(AiError):
    """Raised when model output fails schema validation."""


class CitationError(AiError):
    """Raised when output cites evidence that was not supplied."""


class EmbeddingProviderError(AiError):
    """Raised when OpenAI embeddings stay unavailable after retries."""


# Compatibility aliases used by moved private modules during redesign.
KnowledgeBaseConfigurationError = ConfigurationError
KnowledgeBaseError = AiError
RagConfigurationError = ConfigurationError
RagError = AiError

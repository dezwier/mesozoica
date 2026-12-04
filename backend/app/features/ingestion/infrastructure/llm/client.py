"""JSON from OpenAI for the enrichment jobs, through lfd-llm."""

from __future__ import annotations

import logging
from typing import Any, Optional

from app.core.llm import get_llm

logger = logging.getLogger(__name__)


def call_openai_api(
    prompt: str,
    system_instruction: Optional[str] = None,
    *,
    feature: str,
    log_context: Optional[str] = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Parsed JSON object and its usage ({tokens, cost_usd, model_name}).

    Invalid JSON is retried once; failures raise lfd_llm.LLMError (a RuntimeError).
    """
    result = get_llm().json(prompt, feature=feature, system=system_instruction)
    if not isinstance(result.value, dict):
        raise ValueError("Expected a JSON object from the model")
    usage = result.usage
    logger.debug("openai %s %s tokens=%d", feature, log_context or "", usage.tokens)
    return result.value, {
        "prompt_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "total_tokens": usage.tokens,
        "cost_usd": usage.cost_usd,
        "model_name": usage.model,
    }

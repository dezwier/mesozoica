"""Generate one curated card image and save it as the standard WebP (lfd-images: retries,
3:4 shape; lfd-llm: cost; lfd-media: format)."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

from lfd_images import generate_image
from lfd_llm import LLMUnavailable
from lfd_media.optimize import image_webp

from app.core.llm import get_llm
from app.features.media.infrastructure.image_generation.batch_types import (
    GENERATION_ATTEMPTS,
    GENERATION_RETRY_BACKOFF_SECONDS,
)
from app.features.media.infrastructure.image_generation.postprocess import CARD_SHAPE


@dataclass(frozen=True)
class GenerationAttemptOutcome:
    """Result of generate+save with outer retry attempts."""

    succeeded: bool
    existed: bool = False
    cost_usd: float = 0.0
    error: str = ""
    unavailable: bool = False  # no key, no credit or over a limit: stop the batch


def generate_with_retries(
    prompt: str,
    output_path: Path,
    *,
    feature: str,
    attempts: int = GENERATION_ATTEMPTS,
    backoff_seconds: float = GENERATION_RETRY_BACKOFF_SECONDS,
) -> GenerationAttemptOutcome:
    """Generate a card image into `output_path` (never overwritten), retrying transient failures."""
    if output_path.exists():
        return GenerationAttemptOutcome(succeeded=True, existed=True)
    try:
        image = generate_image(
            get_llm(), prompt, feature=feature, shape=CARD_SHAPE,
            attempts=attempts, backoff_seconds=backoff_seconds, sleep=time.sleep,
        )
    except LLMUnavailable as exc:
        return GenerationAttemptOutcome(succeeded=False, error=str(exc), unavailable=True)
    except Exception as exc:  # noqa: BLE001 - the batch logs it and moves on
        return GenerationAttemptOutcome(succeeded=False, error=str(exc))
    from app.core.media import write_file

    write_file(output_path, image_webp(image.data))
    return GenerationAttemptOutcome(succeeded=True, cost_usd=float(image.usage.cost_usd or 0.0))

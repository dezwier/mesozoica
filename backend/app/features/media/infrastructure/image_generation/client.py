"""Curated card images from OpenAI, through lfd-llm (usage recorded per feature)."""

from __future__ import annotations

import io
import logging
from typing import Any

from lfd_llm import LLMError, LLMUnavailable
from PIL import Image as PILImage
from PIL import ImageOps

from app.core.llm import get_llm
from app.features.media.infrastructure.image_generation.postprocess import (
    crop_to_portrait_3_4,
    resize_portrait_cap,
)

logger = logging.getLogger(__name__)

INTER_GENERATION_DELAY_SECONDS = 3.0


class ImageGenerationError(RuntimeError):
    """Raised when OpenAI image generation fails."""


class ImageGenerationUnavailable(ImageGenerationError):
    """No key, no credit, rate limited or over the daily cap: retrying will not help."""


def generate_image_with_openai(prompt: str, *, feature: str = "image") -> tuple[bytes, dict[str, Any]]:
    """A 3:4 portrait PNG and its usage ({model_name, images_generated, cost_usd})."""
    try:
        result = get_llm().image(prompt, feature=feature)
    except LLMUnavailable as exc:
        raise ImageGenerationUnavailable(str(exc)) from exc
    except LLMError as exc:
        raise ImageGenerationError(str(exc)) from exc
    usage = result.usage
    return _normalize_to_png_bytes(result.value), {
        "model_name": usage.model,
        "images_generated": usage.images,
        "cost_usd": usage.cost_usd,
    }


def _normalize_to_png_bytes(image_bytes: bytes) -> bytes:
    """Apply EXIF fix, RGB conversion, and 3:4 crop before saving downstream."""
    img = PILImage.open(io.BytesIO(image_bytes))
    img = ImageOps.exif_transpose(img)
    if img.mode != "RGB":
        img = img.convert("RGB")
    img = crop_to_portrait_3_4(img)
    img = resize_portrait_cap(img)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def short_generation_error(message: str) -> str:
    """One-line summary for cron terminal output."""
    text = message.strip()
    for prefix in (
        "Failed to generate image: ",
        "OpenAI API error: ",
        "OpenAI API request failed: ",
    ):
        if text.startswith(prefix):
            text = text[len(prefix) :]
    lower = text.lower()
    if "quota exceeded" in lower or "exceeded your current quota" in lower:
        return "quota exceeded"
    if "503" in text or "service unavailable" in lower:
        return "service unavailable"
    if "out of capacity" in lower:
        return "out of capacity"
    if "deadline expired" in lower:
        return "deadline expired"
    if "no longer available" in lower:
        return "model unavailable for this API key"
    if "timeout" in lower:
        return "timeout"
    if len(text) > 120:
        return text[:117] + "..."
    return text

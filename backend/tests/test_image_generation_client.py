"""Curated card images through lfd-llm: PNG out, usage per feature, no retry when unavailable."""

import io
from unittest.mock import patch

import pytest
from lfd_llm import LLMUnavailable, Result, Usage
from PIL import Image

from app.features.media.infrastructure.image_generation.client import (
    ImageGenerationError,
    ImageGenerationUnavailable,
    generate_image_with_openai,
    short_generation_error,
)
from app.features.media.infrastructure.image_generation.runner import generate_with_retries


def _png(width=600, height=600) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), "green").save(buffer, format="PNG")
    return buffer.getvalue()


class _LLM:
    def __init__(self, outcome):
        self.outcome = outcome
        self.features = []

    def image(self, prompt, *, feature):
        self.features.append(feature)
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return Result(self.outcome, Usage(feature=feature, model="gpt-image-2.5-flare", images=1, cost_usd=0.04))


def test_image_is_a_portrait_png_with_its_cost():
    llm = _LLM(_png())
    with patch("app.features.media.infrastructure.image_generation.client.get_llm", return_value=llm):
        image, usage = generate_image_with_openai("a stegosaurus", feature="dinosaur_image")
    assert image[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = Image.open(io.BytesIO(image)).size
    assert width * 4 == height * 3
    assert usage == {"model_name": "gpt-image-2.5-flare", "images_generated": 1, "cost_usd": 0.04}
    assert llm.features == ["dinosaur_image"]


def test_unavailable_is_not_retried(tmp_path):
    llm = _LLM(LLMUnavailable("OpenAI rate or credit limit"))
    with patch("app.features.media.infrastructure.image_generation.client.get_llm", return_value=llm), \
            patch("app.features.media.infrastructure.image_generation.runner.time.sleep") as sleep:
        outcome = generate_with_retries("x", tmp_path / "a.png", feature="tool_image", attempts=3)
    assert not outcome.succeeded and len(llm.features) == 1
    sleep.assert_not_called()


def test_unavailable_is_its_own_error():
    with patch("app.features.media.infrastructure.image_generation.client.get_llm",
               return_value=_LLM(LLMUnavailable("no key"))):
        with pytest.raises(ImageGenerationUnavailable):
            generate_image_with_openai("x")
    assert issubclass(ImageGenerationUnavailable, ImageGenerationError)


def test_short_generation_error():
    assert short_generation_error("OpenAI API error: 503 Service Unavailable") == "service unavailable"

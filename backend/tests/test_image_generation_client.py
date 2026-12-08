"""Curated card images through lfd-images: a 3:4 WebP, its cost, and no retry when unavailable."""

import io
from unittest.mock import patch

from lfd_llm import LLMError, LLMUnavailable, Result, Usage
from PIL import Image

from app.features.media.infrastructure.image_generation.runner import (
    generate_with_retries,
)

_RUNNER = "app.features.media.infrastructure.image_generation.runner"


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


def test_card_image_is_a_portrait_webp_with_its_cost(tmp_path):
    llm = _LLM(_png(1024, 1536))
    with patch(f"{_RUNNER}.get_llm", return_value=llm):
        outcome = generate_with_retries("a stegosaurus", tmp_path / "a.webp", feature="dinosaur_image")
    assert outcome.succeeded and not outcome.existed and outcome.cost_usd == 0.04
    data = (tmp_path / "a.webp").read_bytes()
    assert data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    width, height = Image.open(io.BytesIO(data)).size
    assert width * 4 == height * 3 and height <= 1024
    assert llm.features == ["dinosaur_image"]


def test_existing_image_is_not_generated_again(tmp_path):
    (tmp_path / "a.png").write_bytes(b"old")
    llm = _LLM(_png())
    with patch(f"{_RUNNER}.get_llm", return_value=llm):
        outcome = generate_with_retries("x", tmp_path / "a.png", feature="tool_image")
    assert outcome.existed and llm.features == []
    assert (tmp_path / "a.png").read_bytes() == b"old"


def test_unavailable_is_not_retried_and_stops_the_batch(tmp_path):
    llm = _LLM(LLMUnavailable("OpenAI rate or credit limit"))
    with patch(f"{_RUNNER}.get_llm", return_value=llm), patch(f"{_RUNNER}.time.sleep") as sleep:
        outcome = generate_with_retries("x", tmp_path / "a.png", feature="tool_image", attempts=3)
    assert not outcome.succeeded and outcome.unavailable and len(llm.features) == 1
    sleep.assert_not_called()


def test_other_errors_are_retried(tmp_path):
    llm = _LLM(LLMError("503 Service Unavailable"))
    with patch(f"{_RUNNER}.get_llm", return_value=llm), patch(f"{_RUNNER}.time.sleep"):
        outcome = generate_with_retries("x", tmp_path / "a.png", feature="tool_image", attempts=3)
    assert not outcome.succeeded and not outcome.unavailable and len(llm.features) == 3
    assert not (tmp_path / "a.png").exists()

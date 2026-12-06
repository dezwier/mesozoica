"""Tests for 3:4 portrait post-processing."""

from __future__ import annotations

import io
from pathlib import Path

from app.features.media.infrastructure.image_generation.postprocess import (
    process_image_bytes,
    save_processed_png,
)
from PIL import Image as PILImage


def _make_image(width: int, height: int, color: str = "red") -> bytes:
    img = PILImage.new("RGB", (width, height), color=color)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def _size(data: bytes) -> tuple[int, int]:
    return PILImage.open(io.BytesIO(data)).size


def test_square_becomes_a_capped_3_4_portrait():
    assert _size(process_image_bytes(_make_image(1024, 1024))) == (768, 1024)


def test_landscape_is_cropped_to_3_4():
    width, height = _size(process_image_bytes(_make_image(1600, 900)))
    assert abs((width / height) - (3 / 4)) < 0.02


def test_small_images_are_not_upscaled():
    assert _size(process_image_bytes(_make_image(300, 400))) == (300, 400)


def test_process_image_bytes_returns_png():
    processed = process_image_bytes(_make_image(1200, 800))
    img = PILImage.open(io.BytesIO(processed))
    assert img.format == "PNG"
    width, height = img.size
    assert abs((width / height) - (3 / 4)) < 0.02


def test_save_processed_png_writes_file(tmp_path: Path):
    output = tmp_path / "Tyrannosaurus.png"
    save_processed_png(_make_image(1024, 1024), output)
    assert output.is_file()
    img = PILImage.open(output)
    assert img.format == "PNG"

"""Curated card images are stored as 3:4 portrait PNGs, at most 768×1024 (lfd-images shapes them)."""

from __future__ import annotations

from pathlib import Path

from lfd_images import Shape, render

CARD_SHAPE = Shape(aspect=(3, 4), max_width=768, max_height=1024)


def process_image_bytes(image_bytes: bytes) -> bytes:
    """Any image as a card image: 3:4 PNG, EXIF rotation applied, size capped."""
    return render(image_bytes, CARD_SHAPE)


def save_processed_png(image_bytes: bytes, output_path: Path) -> Path:
    """Shape and write without overwriting."""
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing image: {output_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(process_image_bytes(image_bytes))
    return output_path

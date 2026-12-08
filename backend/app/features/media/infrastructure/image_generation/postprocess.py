"""Curated card images are 3:4 portraits, at most 768×1024 (lfd-images shapes them), stored as WebP."""

from __future__ import annotations

from lfd_images import Shape

CARD_SHAPE = Shape(aspect=(3, 4), max_width=768, max_height=1024)


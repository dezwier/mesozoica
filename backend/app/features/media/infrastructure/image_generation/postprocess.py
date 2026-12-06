"""Curated card images are stored as 3:4 portrait PNGs, at most 768×1024 (lfd-images shapes them)."""

from __future__ import annotations


from lfd_images import Shape

CARD_SHAPE = Shape(aspect=(3, 4), max_width=768, max_height=1024)


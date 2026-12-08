"""Curated tool card images: a NamedCardImages (see curated_images/named_cards.py)."""

from __future__ import annotations

from app.features.media.application.curated_images.named_cards import NamedCardImages, NamedImageMatch


class ImageFileMatch(NamedImageMatch):
    @property
    def tool_name(self) -> str:
        return self.name


CARDS = NamedCardImages(
    plural="tools",
    upload_slug="tool",
    header_word="Tool",
    env_prefix="TOOL",
    match_type=ImageFileMatch,
)
CURATED_MEDIA_PATH = CARDS.media_path

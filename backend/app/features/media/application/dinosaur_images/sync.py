"""Curated dinosaur card images: a NamedCardImages (see curated_images/named_cards.py)."""

from __future__ import annotations

from app.features.media.application.curated_images.named_cards import NamedCardImages, NamedImageMatch


class ImageFileMatch(NamedImageMatch):
    @property
    def dinosaur_name(self) -> str:
        return self.name


CARDS = NamedCardImages(
    plural="dinosaurs",
    upload_slug="dinosaur",
    header_word="Dinosaur",
    env_prefix="DINOSAUR",
    match_type=ImageFileMatch,
)
CURATED_MEDIA_PATH = CARDS.media_path

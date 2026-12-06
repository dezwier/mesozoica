"""Curated dinosaur card image helpers and sync (a NamedCardImages, see curated_images/named_cards.py)."""

from __future__ import annotations

from pathlib import Path

from app.features.media.application.curated_images.common import (
    ALLOWED_IMAGE_EXTENSIONS,
    DEFAULT_PRODUCTION_BASE_URL,
    file_content_version,
    is_allowed_image_filename,
    normalize_public_base_url,
    resolve_public_base_url_for_sync,
    scan_local_image_files,
)
from app.features.media.application.curated_images.named_cards import NamedCardImages, NamedImageMatch
from app.features.media.application.curated_images.versions import VersionedImageFile
from app.features.media.infrastructure.image_generation.prompting import dinosaur_image_prompt_template


class ImageFileMatch(NamedImageMatch):
    @property
    def dinosaur_name(self) -> str:
        return self.name


CARDS = NamedCardImages(
    plural="dinosaurs",
    upload_slug="dinosaur",
    header_word="Dinosaur",
    env_prefix="DINOSAUR",
    prompt_template=dinosaur_image_prompt_template,
    match_type=ImageFileMatch,
)
CURATED_MEDIA_PATH = CARDS.media_path


def build_curated_image_url(public_base_url: str, filename: str, *, version: str | None = None) -> str:
    return CARDS.build_url(public_base_url, filename, version=version)


def is_curated_image_url(url: str | None) -> bool:
    return CARDS.is_curated_url(url)


def match_image_files(
    files: list[Path] | list[VersionedImageFile], dinosaur_names: set[str]
) -> tuple[list[ImageFileMatch], list[Path]]:
    return CARDS.match_files(files, dinosaur_names)


def remote_image_exists(*, public_base_url: str, filename: str) -> bool:
    return CARDS.remote_exists(public_base_url=public_base_url, filename=filename)


def upload_file_to_railway(
    *, local_path: Path, remote_filename: str, public_base_url: str, sync_secret: str, dry_run: bool = False
) -> None:
    CARDS.upload(
        local_path=local_path,
        remote_filename=remote_filename,
        public_base_url=public_base_url,
        sync_secret=sync_secret,
        dry_run=dry_run,
    )


def resolve_local_source_dir_for_sync() -> Path:
    return CARDS.source_dir()


def prepare_local_source_for_sync() -> Path:
    return CARDS.prepare_source()


def collect_versioned_matches(dinosaur_names: set[str]) -> tuple[list[ImageFileMatch], list[Path]]:
    return CARDS.collect_matches(dinosaur_names)


def latest_relative_path_for_dinosaur(*, dinosaur_name: str, root: Path | None = None) -> tuple[str, Path] | None:
    return CARDS.latest(dinosaur_name, root)


def catalog_relative_path_for_dinosaur(*, dinosaur_name: str, root: Path | None = None) -> tuple[str, Path] | None:
    """Relative path for catalog cards — always the Original version when present."""
    return CARDS.catalog(dinosaur_name, root)


__all__ = [
    "ALLOWED_IMAGE_EXTENSIONS",
    "CURATED_MEDIA_PATH",
    "DEFAULT_PRODUCTION_BASE_URL",
    "ImageFileMatch",
    "build_curated_image_url",
    "catalog_relative_path_for_dinosaur",
    "collect_versioned_matches",
    "file_content_version",
    "is_allowed_image_filename",
    "is_curated_image_url",
    "latest_relative_path_for_dinosaur",
    "match_image_files",
    "normalize_public_base_url",
    "prepare_local_source_for_sync",
    "remote_image_exists",
    "resolve_local_source_dir_for_sync",
    "resolve_public_base_url_for_sync",
    "scan_local_image_files",
    "upload_file_to_railway",
]

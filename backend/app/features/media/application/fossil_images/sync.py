"""Curated fossil card images, named after the fossil id."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.features.media.application.curated_images.named_cards import CardImages
from app.features.media.application.curated_images.versions import (
    VersionedImageFile,
    latest_version_with_stem,
)

CARDS = CardImages(plural="fossils", upload_slug="fossil", header_word="Fossil", env_prefix="FOSSIL")
CURATED_MEDIA_PATH = CARDS.media_path


@dataclass(frozen=True)
class FossilImageFileMatch:
    path: Path
    filename: str
    relative_path: str
    version: str
    fossil_id: int


def match_image_files(
    files: list[Path] | list[VersionedImageFile],
    fossil_ids: set[int],
) -> tuple[list[FossilImageFileMatch], list[Path]]:
    """Return (matched, unmatched); file stem matches fossil.id."""
    matched: list[FossilImageFileMatch] = []
    unmatched: list[Path] = []
    seen: set[tuple[int, str]] = set()

    for item in files:
        if isinstance(item, VersionedImageFile):
            path = item.path
            stem = Path(item.filename).stem
            version_name = item.version
        else:
            path = item
            stem = path.stem
            version_name = "flat"

        try:
            fossil_id = int(stem)
        except ValueError:
            unmatched.append(path)
            continue
        if fossil_id not in fossil_ids:
            unmatched.append(path)
            continue

        filename = f"{fossil_id}{path.suffix.lower()}"
        relative_path = (
            f"{version_name}/{filename}"
            if version_name and version_name != "flat"
            else filename
        )
        seen_key = (fossil_id, version_name)
        if seen_key in seen:
            unmatched.append(path)
            continue

        matched.append(
            FossilImageFileMatch(
                path=path,
                filename=filename,
                relative_path=relative_path,
                version=version_name,
                fossil_id=fossil_id,
            )
        )
        seen.add(seen_key)
    return matched, unmatched


def latest_relative_path_for_fossil(
    root: Path,
    fossil_id: int,
) -> tuple[str, Path] | None:
    found = latest_version_with_stem(root, str(fossil_id), case_insensitive=False)
    if found is None:
        return None
    info, path = found
    return f"{info.name}/{path.name}", path

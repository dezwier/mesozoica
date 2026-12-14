"""Find a card picture by stem inside one curated image version folder."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from app.features.media.application.curated_images.common import ALLOWED_IMAGE_EXTENSIONS


def find_image_in_version(
    version_path: Path,
    stem: str,
    *,
    case_insensitive: bool = False,
) -> Path | None:
    """Return the image path for ``stem`` inside a version folder, if present.

    The stored WebP wins over a PNG or JPEG of the same stem (left while converting).
    """
    try:
        mtime_ns = version_path.stat().st_mtime_ns
    except OSError:
        return None
    if not version_path.is_dir():
        return None
    exact, folded = _version_folder_index(str(version_path), mtime_ns)
    if case_insensitive:
        return folded.get(stem.lower())
    return exact.get(stem)


@lru_cache(maxsize=256)
def _version_folder_index(
    version_path: str, mtime_ns: int
) -> tuple[dict[str, Path], dict[str, Path]]:
    """Stem -> image path in one version folder, exact and lower-cased; first wins.

    Keyed on the folder's mtime, which changes whenever a file is added, removed or
    replaced in it, so card lists stop listing and sorting the folder once per card.
    """
    del mtime_ns  # cache key only
    folder = Path(version_path)
    exact: dict[str, Path] = {}
    folded: dict[str, Path] = {}
    for path in sorted(folder.iterdir(), key=lambda p: (p.suffix.lower() != ".webp", p.name)):
        if path.suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS or not path.is_file():
            continue
        exact.setdefault(path.stem, path)
        folded.setdefault(path.stem.lower(), path)
    return exact, folded

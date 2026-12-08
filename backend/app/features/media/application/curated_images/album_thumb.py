"""Album-grid WebP thumbs derived from full curated card images (lfd_media.optimize.thumbnail_webp)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable

from lfd_media.optimize import thumbnail_webp

from app.features.media.application.curated_images.common import (
    is_allowed_image_filename,
    needs_curated_image_resync,
)
from app.features.media.application.curated_images.versions import (
    load_image_versions,
    scan_versioned_image_files,
)

logger = logging.getLogger(__name__)

ALBUM_DIR_NAME = "album"
ALBUM_EXT = ".webp"


def album_relative_path_for(full_relative_path: str) -> str:
    """Map ``Original/Name.png`` → ``Original/album/Name.webp``."""
    text = full_relative_path.strip().replace("\\", "/")
    parts = [p for p in text.split("/") if p]
    if len(parts) != 2:
        raise ValueError(
            f"Expected versioned full image path like Original/Name.png, "
            f"got {full_relative_path!r}"
        )
    version, filename = parts
    stem = Path(filename).stem
    if not stem:
        raise ValueError(f"Invalid image filename in path: {full_relative_path!r}")
    return f"{version}/{ALBUM_DIR_NAME}/{stem}{ALBUM_EXT}"


def album_local_path_for(local_full_path: Path, full_relative_path: str) -> Path:
    """Local disk path for the album thumb beside the full image version folder."""
    # full lives at .../version/file; album at .../version/album/stem.webp
    return local_full_path.parent / ALBUM_DIR_NAME / Path(
        album_relative_path_for(full_relative_path)
    ).name


def list_local_album_relative_paths(root: Path) -> list[str]:
    """Album thumbs already present under version folders on disk."""
    paths: list[str] = []
    if not root.is_dir():
        return paths
    for version in load_image_versions(root):
        album_dir = version.path / ALBUM_DIR_NAME
        if not album_dir.is_dir():
            continue
        for path in sorted(album_dir.iterdir()):
            if path.is_file() and is_allowed_image_filename(path.name):
                paths.append(f"{version.name}/{ALBUM_DIR_NAME}/{path.name}")
    return paths


def derived_album_relative_paths(root: Path) -> set[str]:
    """Album paths implied by every versioned full image (even if thumb missing locally)."""
    return {
        album_relative_path_for(item.relative_path)
        for item in scan_versioned_image_files(root)
    }


def write_album_thumb(source_path: Path, dest_path: Path) -> Path:
    """The standard thumbnail (lfd_media: WebP within 512 px, so 384x512 for 3:4 card art)."""
    from app.core.media import write_file

    return write_file(dest_path, thumbnail_webp(source_path.read_bytes()))


def ensure_local_album_thumb(
    *,
    local_full_path: Path,
    full_relative_path: str,
    overwrite: bool = False,
) -> Path:
    """Write/refresh ``{version}/album/{stem}.webp`` next to the full card art.

    Regenerates when missing, ``overwrite`` is set, or the full image is newer.
    """
    thumb_path = album_local_path_for(local_full_path, full_relative_path)
    needs_write = overwrite or not thumb_path.is_file()
    if not needs_write:
        try:
            needs_write = local_full_path.stat().st_mtime > thumb_path.stat().st_mtime
        except OSError:
            needs_write = True
    if needs_write:
        logger.info("Write local album %s", album_relative_path_for(full_relative_path))
        write_album_thumb(local_full_path, thumb_path)
    return thumb_path


UploadFileFn = Callable[..., None]


def sync_album_thumb_for_image(
    *,
    local_full_path: Path,
    full_relative_path: str,
    public_base_url: str,
    curated_media_path: str,
    sync_secret: str,
    upload_file: UploadFileFn,
    overwrite: bool = False,
    dry_run: bool = False,
) -> bool:
    """Ensure a local album thumb exists, then upload when remote is missing/stale.

    Returns True when an upload was performed (or would be, in dry-run).
    """
    album_rel = album_relative_path_for(full_relative_path)
    thumb_path = album_local_path_for(local_full_path, full_relative_path)

    if dry_run:
        would_write = overwrite or not thumb_path.is_file()
        if not would_write and thumb_path.is_file():
            try:
                would_write = (
                    local_full_path.stat().st_mtime > thumb_path.stat().st_mtime
                )
            except OSError:
                would_write = True
        if would_write:
            logger.info("Would write local album %s", album_rel)
        if not needs_curated_image_resync(
            overwrite=overwrite,
            local_path=thumb_path if thumb_path.is_file() else local_full_path,
            main_image_url=None,
            public_base_url=public_base_url,
            filename=album_rel,
            curated_media_path=curated_media_path,
        ):
            return False
        logger.info("Would upload album %s", album_rel)
        return True

    thumb_path = ensure_local_album_thumb(
        local_full_path=local_full_path,
        full_relative_path=full_relative_path,
        overwrite=overwrite,
    )

    if not needs_curated_image_resync(
        overwrite=overwrite,
        local_path=thumb_path,
        main_image_url=None,
        public_base_url=public_base_url,
        filename=album_rel,
        curated_media_path=curated_media_path,
    ):
        return False

    logger.info("Upload album %s", album_rel)
    upload_file(
        local_path=thumb_path,
        remote_filename=album_rel,
        public_base_url=public_base_url,
        sync_secret=sync_secret,
    )
    return True

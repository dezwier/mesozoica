"""Curated fossil card image helpers and sync."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.features.media.application.curated_images.common import (
    ALLOWED_IMAGE_EXTENSIONS,
    DEFAULT_PRODUCTION_BASE_URL,
    file_content_version,
    is_allowed_image_filename,
    needs_curated_image_resync,
    normalize_public_base_url,
    remote_curated_image_exists,
    resolve_public_base_url_for_sync,
    scan_local_image_files,
    upload_curated_image_to_railway,
    version_from_curated_url,
)
from app.features.media.application.curated_images.common import (
    resolve_local_source_dir_for_sync as _resolve_local_source_dir,
)
from app.features.media.application.curated_images.versions import (
    VersionedImageFile,
    build_versioned_media_url,
    latest_version_with_stem,
    scan_versioned_image_files,
)

CURATED_MEDIA_PATH = "/media/fossils/"


@dataclass(frozen=True)
class FossilImageFileMatch:
    path: Path
    filename: str
    relative_path: str
    version: str
    fossil_id: int


def build_curated_image_url(
    public_base_url: str,
    filename: str,
    *,
    version: str | None = None,
) -> str:
    return build_versioned_media_url(
        public_base_url,
        CURATED_MEDIA_PATH,
        filename,
        content_version=version,
    )


def is_curated_image_url(url: str | None) -> bool:
    if not url:
        return False
    return CURATED_MEDIA_PATH in url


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


def remote_image_exists(*, public_base_url: str, filename: str) -> bool:
    return remote_curated_image_exists(
        public_base_url=public_base_url,
        curated_media_path=CURATED_MEDIA_PATH,
        filename=filename,
    )


def needs_image_resync(
    *,
    overwrite: bool,
    local_path: Path,
    main_image_url: str | None,
    public_base_url: str,
    filename: str,
) -> bool:
    return needs_curated_image_resync(
        overwrite=overwrite,
        local_path=local_path,
        main_image_url=main_image_url,
        public_base_url=public_base_url,
        filename=filename,
        curated_media_path=CURATED_MEDIA_PATH,
    )


def upload_file_to_railway(
    *,
    local_path: Path,
    remote_filename: str,
    public_base_url: str,
    sync_secret: str,
    dry_run: bool = False,
) -> None:
    upload_curated_image_to_railway(
        local_path=local_path,
        remote_filename=remote_filename,
        public_base_url=public_base_url,
        sync_secret=sync_secret,
        admin_upload_path="/api/v1/admin/fossil-images",
        sync_header_name="X-Fossil-Image-Sync-Key",
        sync_secret_env_var="FOSSIL_IMAGE_SYNC_SECRET",
        dry_run=dry_run,
    )


def resolve_local_source_dir_for_sync() -> Path:
    return _resolve_local_source_dir(
        source_env_var="FOSSIL_IMAGES_SOURCE_DIR",
        default_repo_subdir="images/fossils",
    )


def scan_fossil_image_files(root: Path) -> list[VersionedImageFile] | list[Path]:
    versioned = scan_versioned_image_files(root)
    if versioned:
        return versioned
    return scan_local_image_files(root)


__all__ = [
    "ALLOWED_IMAGE_EXTENSIONS",
    "CURATED_MEDIA_PATH",
    "DEFAULT_PRODUCTION_BASE_URL",
    "FossilImageFileMatch",
    "build_curated_image_url",
    "file_content_version",
    "is_allowed_image_filename",
    "is_curated_image_url",
    "latest_relative_path_for_fossil",
    "match_image_files",
    "needs_image_resync",
    "normalize_public_base_url",
    "remote_image_exists",
    "resolve_local_source_dir_for_sync",
    "resolve_public_base_url_for_sync",
    "scan_fossil_image_files",
    "scan_local_image_files",
    "upload_file_to_railway",
    "version_from_curated_url",
]

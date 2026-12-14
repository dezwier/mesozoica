"""Shared path, scan, and upload helpers for curated card images."""

from __future__ import annotations

import hashlib
import os
import re
from datetime import timezone
from email.utils import parsedate_to_datetime
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

import httpx
from lfd_media.optimize import webp_name

from app.core.config import settings

ALLOWED_IMAGE_EXTENSIONS = frozenset({".webp", ".jpg", ".jpeg", ".png"})
# Card art arrives (and was stored before) as PNG or JPEG; the media standard
# (lfd_media.optimize, learnfromdata shared/media/SPEC.md "Formats") stores it as WebP.
CONVERTED_IMAGE_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png"})
DEFAULT_PRODUCTION_BASE_URL = "https://mesozoica-production.up.railway.app"


def _resolve_backend_dir() -> Path:
    """Directory that contains ``app/`` (repo ``backend/``), robust to file moves."""
    for parent in Path(__file__).resolve().parents:
        if (parent / "app" / "core" / "config.py").is_file():
            return parent
    raise RuntimeError("Could not locate backend directory from curated_images.common")


_BACKEND_DIR = _resolve_backend_dir()

# Pre-images/ volume layouts kept for Railway volumes that were never migrated.
_LEGACY_DATA_SUBDIRS = {
    "images/dinosaurs": "dinosaur-images",
    "images/fossils": "fossil-images",
    "images/site-types": "site-type-images",
    "images/tools": "tool-images",
}


def is_allowed_image_filename(filename: str) -> bool:
    return Path(filename).suffix.lower() in ALLOWED_IMAGE_EXTENSIONS


def stored_image_name(name: str) -> str:
    """The name an image is stored under: ``Original/T rex.png`` -> ``Original/T rex.webp``.

    Other files (meta.yaml, WebP album thumbs) keep their name.
    """
    return webp_name(name) if Path(name).suffix.lower() in CONVERTED_IMAGE_EXTENSIONS else name


def scan_local_image_files(source_dir: Path) -> list[Path]:
    if not source_dir.is_dir():
        return []
    return [
        path
        for path in sorted(source_dir.iterdir())
        if path.is_file() and is_allowed_image_filename(path.name)
    ]


def _dir_has_image_files(path: Path) -> bool:
    """True when path has flat images or images under version folders (vN/)."""
    from app.features.media.application.curated_images.versions import dir_has_versioned_or_flat_images

    return dir_has_versioned_or_flat_images(path)


def resolve_local_source_dir_for_sync(
    *,
    source_env_var: str,
    default_repo_subdir: str,
) -> Path:
    """Repo image folder used as the local sync source.

    Intentionally ignores server-side storage env vars (e.g. DINOSAUR_IMAGES_DIR
    on Railway at /data/images/dinosaurs). Override with *_SOURCE_DIR when needed.
    """
    override = os.getenv(source_env_var, "").strip()
    if override:
        path = Path(override)
        if path.is_absolute():
            return path
        return (_BACKEND_DIR / path).resolve()
    return (_BACKEND_DIR.parent / default_repo_subdir).resolve()


def resolve_curated_storage_dir(
    *,
    configured_dir: str,
    default_relative: str,
    data_root: str,
    subdir_name: str,
) -> Path:
    """Resolve server-side storage directory for served/uploaded images."""
    configured = configured_dir.strip()
    root = data_root.strip()

    if configured and configured != default_relative:
        path = Path(configured)
        if path.is_absolute():
            return path
        return (_BACKEND_DIR / path).resolve()

    if root:
        primary = (Path(root) / subdir_name).resolve()
        legacy_name = _LEGACY_DATA_SUBDIRS.get(subdir_name)
        if legacy_name:
            legacy = (Path(root) / legacy_name).resolve()
            # Prefer the new layout when populated; otherwise keep serving the
            # pre-migration volume folder (tools/site-types still live there).
            if _dir_has_image_files(primary):
                return primary
            if _dir_has_image_files(legacy):
                return legacy
        return primary

    path = Path(configured or default_relative)
    if path.is_absolute():
        return path
    return (_BACKEND_DIR / path).resolve()


def file_content_version(local_path: Path) -> str:
    """Short content hash for cache-busting curated image URLs after re-sync.

    Card lists ask for one per card on every request, and card art is about 2 MB a
    picture, so the hash is kept per file and only read again when the file changes
    (another inode, size or mtime: the media cache replaces files, never rewrites them).
    """
    path = Path(local_path)
    st = path.stat()
    return _content_version(str(path), st.st_ino, st.st_size, st.st_mtime_ns)


@lru_cache(maxsize=16384)
def _content_version(path: str, ino: int, size: int, mtime_ns: int) -> str:
    del ino, size, mtime_ns  # cache key only
    digest = hashlib.md5()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()[:12]


def version_from_curated_url(url: str | None) -> str | None:
    if not url or "?v=" not in url:
        return None
    return url.rsplit("?v=", 1)[-1].split("&", 1)[0] or None


def _parse_http_last_modified(value: str | None) -> float | None:
    """Parse an HTTP Last-Modified header to a UTC unix timestamp."""
    if not value or not value.strip():
        return None
    try:
        dt = parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError, OverflowError):
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def head_remote_curated_image(
    *,
    public_base_url: str,
    curated_media_path: str,
    filename: str,
) -> tuple[bool, float | None]:
    """HEAD a served curated image.

    Returns ``(exists, last_modified_unix)``. ``last_modified_unix`` is None when
    the file is missing or the response has no usable Last-Modified header.
    """
    media_path = curated_media_path if curated_media_path.endswith("/") else f"{curated_media_path}/"
    url = f"{public_base_url.rstrip('/')}{media_path}{quote(filename, safe='/')}"
    try:
        response = httpx.head(url, timeout=30.0, follow_redirects=True)
    except httpx.HTTPError:
        return False, None
    if response.status_code != 200:
        return False, None
    return True, _parse_http_last_modified(response.headers.get("last-modified"))


def needs_curated_image_resync(
    *,
    overwrite: bool,
    local_path: Path,
    main_image_url: str | None,
    public_base_url: str,
    filename: str,
    curated_media_path: str,
) -> bool:
    """Return True when the local file should be uploaded.

    When the remote file already exists, upload only if the local file's mtime is
    strictly later than the remote Last-Modified (or when ``overwrite`` is set).
    ``main_image_url`` is unused for the upload decision; callers still refresh
    DB URLs separately.
    """
    del main_image_url  # DB URL refresh is handled by sync scripts after upload.
    if overwrite:
        return True

    exists, remote_mtime = head_remote_curated_image(
        public_base_url=public_base_url,
        curated_media_path=curated_media_path,
        filename=filename,
    )
    if not exists:
        return True
    if remote_mtime is None:
        # Remote is present but ageless — do not overwrite without --overwrite.
        return False
    return local_path.stat().st_mtime > remote_mtime


def remote_curated_image_exists(
    *,
    public_base_url: str,
    curated_media_path: str,
    filename: str,
) -> bool:
    """Return True when the image is already served from Railway."""
    exists, _ = head_remote_curated_image(
        public_base_url=public_base_url,
        curated_media_path=curated_media_path,
        filename=filename,
    )
    return exists


def upload_curated_image_to_railway(
    *,
    local_path: Path,
    remote_filename: str,
    public_base_url: str,
    sync_secret: str,
    admin_upload_path: str,
    sync_header_name: str,
    sync_secret_env_var: str,
    dry_run: bool = False,
) -> None:
    """Upload a local image to the deployed API (persists on Railway volume)."""
    secret = sync_secret.strip()
    if not dry_run and not secret:
        raise RuntimeError(f"{sync_secret_env_var} must be set to upload images to Railway.")

    upload_root = admin_upload_path.rstrip("/")
    url = (
        f"{public_base_url.rstrip('/')}/{upload_root.lstrip('/')}/"
        f"{quote(remote_filename, safe='/')}"
    )
    if dry_run:
        return

    response = httpx.put(
        url,
        content=local_path.read_bytes(),
        headers={
            "Content-Type": "application/octet-stream",
            sync_header_name: secret,
        },
        timeout=120.0,
    )
    if response.status_code >= 400:
        detail = response.text.strip() or response.reason_phrase
        raise RuntimeError(
            f"Failed to upload {local_path.name} to {url}: HTTP {response.status_code} {detail}"
        )


def resolve_public_base_url_for_sync() -> str:
    """Prefer explicit PUBLIC_BASE_URL; fall back to Railway domain or production default."""
    explicit = settings.public_base_url.strip()
    if explicit and not _is_localhost_url(explicit):
        return normalize_public_base_url(explicit)

    railway_domain = os.getenv("RAILWAY_PUBLIC_DOMAIN", "").strip()
    if railway_domain:
        host = railway_domain if railway_domain.startswith("http") else f"https://{railway_domain}"
        return normalize_public_base_url(host)

    return normalize_public_base_url(DEFAULT_PRODUCTION_BASE_URL)


def normalize_public_base_url(value: str) -> str:
    trimmed = value.strip()
    if not trimmed:
        raise ValueError("PUBLIC_BASE_URL must not be empty.")
    if not re.match(r"^https?://", trimmed, re.IGNORECASE):
        raise ValueError("PUBLIC_BASE_URL must start with http:// or https://")
    return trimmed.rstrip("/")


def _is_localhost_url(value: str) -> bool:
    lowered = value.lower()
    return "127.0.0.1" in lowered or "localhost" in lowered

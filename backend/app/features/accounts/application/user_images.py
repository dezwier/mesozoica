"""Profile image storage: the standard WebP thumbnail (lfd_media.optimize, at most 512 px)."""

from __future__ import annotations

import secrets
from pathlib import Path

from lfd_media.optimize import thumbnail_webp

from app.core.config import settings
from app.core.media import delete_file, write_file

# Older uploads were stored as JPEG (users/<name>.jpg); their URLs keep working.
_STORED_SUFFIXES = (".webp", ".jpg")


def profile_webp(content: bytes) -> bytes:
    """An uploaded photo as the stored profile image. Raises ``ValueError`` when it is not one."""
    try:
        return thumbnail_webp(content)
    except Exception as error:  # noqa: BLE001 - Pillow raises several kinds
        raise ValueError(f"Invalid image file: {error}") from error


def user_image_name(user_id: int) -> str:
    """A new file name per upload, by user id: usernames change and are taken over, and a
    new name is a new URL (photos are served with a long cache)."""
    return f"{int(user_id)}-{secrets.token_hex(4)}.webp"


def user_image_url(name: str) -> str:
    return f"/media/users/{name}"


def save_user_image(name: str, image_bytes: bytes) -> Path:
    return write_file(settings.resolved_user_images_dir / name, image_bytes)


def delete_user_image_file(image_url: str | None) -> None:
    if not image_url:
        return
    filename = image_url.rsplit("/", 1)[-1]
    if not filename.endswith(_STORED_SUFFIXES):
        return
    delete_file(settings.resolved_user_images_dir / filename)

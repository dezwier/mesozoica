"""Profile image storage (the JPEG itself is the shared lfd-account ``profile_jpeg``)."""

from __future__ import annotations

from pathlib import Path

from app.core.config import settings
from app.core.media import delete_file, write_file


def save_user_image(username: str, image_bytes: bytes) -> Path:
    return write_file(settings.resolved_user_images_dir / f"{username}.jpg", image_bytes)


def delete_user_image_file(image_url: str | None) -> None:
    if not image_url:
        return
    filename = image_url.rsplit("/", 1)[-1]
    if not filename.endswith(".jpg"):
        return
    delete_file(settings.resolved_user_images_dir / filename)

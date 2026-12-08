"""Profile image storage (the JPEG itself is the shared lfd-account ``profile_jpeg``)."""

from __future__ import annotations

from pathlib import Path

from app.core.config import settings
from app.core.media import mirror_delete, mirror_put


def save_user_image(username: str, image_bytes: bytes) -> Path:
    directory = settings.resolved_user_images_dir
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{username}.jpg"
    path.write_bytes(image_bytes)
    mirror_put(path)
    return path


def delete_user_image_file(image_url: str | None) -> None:
    if not image_url:
        return
    filename = image_url.rsplit("/", 1)[-1]
    if not filename.endswith(".jpg"):
        return
    path = settings.resolved_user_images_dir / filename
    if path.exists():
        path.unlink()
        mirror_delete(path)

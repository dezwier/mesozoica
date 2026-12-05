"""Mesozoica's media on the shared lfd-media store (learnfromdata/shared/media).

Bucket ``mesozoica-media`` (Cloudflare R2), public at ``MEDIA_PUBLIC_URL``.
The volume folders stay the working copy (curation writes, versions, prune);
every write and delete there is mirrored to the bucket, and on startup a
background sync uploads whatever the bucket is missing. With
``MEDIA_PUBLIC_URL`` set, ``/media/...`` redirects to the bucket (the CDN serves
the bytes); without it the volume serves them.

Keys: ``<kind>/<path under that kind's folder>``, the same as the URL path
after ``/media/``.
"""
from __future__ import annotations

import logging
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from lfd_media import MediaConfig, MediaStore
from lfd_media.fastapi import media_router

from app.core.config import settings

logger = logging.getLogger(__name__)

_media: MediaStore | None = None


def get_media() -> MediaStore:
    global _media
    if _media is None:
        _media = MediaStore(MediaConfig.from_env(local_dir=os.getenv("RAILWAY_VOLUME_MOUNT_PATH") or "media"))
    return _media


def media_roots() -> dict[str, Path]:
    """URL kind (``/media/<kind>``) -> its folder on the volume."""
    return {
        "dinosaurs": settings.resolved_dinosaur_images_dir,
        "fossils": settings.resolved_fossil_images_dir,
        "site-types": settings.resolved_site_type_images_dir,
        "tools": settings.resolved_tool_images_dir,
        "users": settings.resolved_user_images_dir,
    }


def key_for_path(path: Path) -> str | None:
    """The bucket key of a file under one of the media folders."""
    resolved = Path(path).resolve()
    for kind, root in media_roots().items():
        try:
            rel = resolved.relative_to(root.resolve())
        except ValueError:
            continue
        return f"{kind}/{rel.as_posix()}"
    return None


def mirror_put(path: Path) -> None:
    """Copy a file just written on the volume to the bucket (best effort)."""
    store = get_media()
    if not store.uses_bucket:
        return
    key = key_for_path(path)
    if key is None:
        return
    try:
        store.put(key, Path(path).read_bytes())
    except Exception:  # noqa: BLE001 - the startup sync retries it
        logger.warning("media mirror put %s failed", key, exc_info=True)


def mirror_delete(path: Path) -> None:
    """Delete the bucket copy of a file just removed from the volume (best effort)."""
    store = get_media()
    if not store.uses_bucket:
        return
    key = key_for_path(path)
    if key is not None:
        store.delete(key)


def sync_to_bucket() -> dict[str, int]:
    """Upload volume files the bucket lacks, or has an older copy of."""
    store = get_media()
    counts = {"uploaded": 0, "kept": 0, "failed": 0}
    if not store.uses_bucket:
        return counts
    for kind, root in media_roots().items():
        if not root.is_dir():
            continue
        remote = dict(store.list(kind + "/"))
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            key = f"{kind}/{path.relative_to(root).as_posix()}"
            local_mtime = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
            seen = remote.get(key)
            if key in remote and (seen is None or seen >= local_mtime):
                counts["kept"] += 1
                continue
            try:
                store.put(key, path.read_bytes())
                counts["uploaded"] += 1
            except Exception:  # noqa: BLE001
                counts["failed"] += 1
                logger.warning("media sync %s failed", key, exc_info=True)
    logger.info("media sync to bucket: %s", counts)
    return counts


def start_background_sync() -> None:
    if get_media().uses_bucket:
        threading.Thread(target=sync_to_bucket, name="media-sync", daemon=True).start()


def mount_media(app: FastAPI) -> None:
    """``/media/<kind>/...``: the bucket's public URL when set, else the volume."""
    store = get_media()
    for kind, root in media_roots().items():
        if store.config.public_url:
            app.include_router(media_router(store, f"/media/{kind}", f"{kind}/"))
        else:
            root.mkdir(parents=True, exist_ok=True)
            app.mount(f"/media/{kind}", StaticFiles(directory=str(root)), name=f"{kind}-images")

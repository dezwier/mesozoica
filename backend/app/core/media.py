"""Mesozoica's media on the shared lfd-media store (learnfromdata/shared/media).

The bucket (``mesozoica-media`` on Cloudflare R2, ``mesozoica-media-staging`` in staging) is
the only stored copy. The media folders on the container's disk are a cache of it: on
startup the API downloads what it lacks, and every few minutes it picks up what other
processes wrote or deleted. Writes go to the bucket first (:func:`write_file`,
:func:`delete_file`), so the cache never holds a file the bucket does not.

The curation code reads the cached folders as before (versions, meta.yaml, listings).
With ``MEDIA_PUBLIC_URL`` set, ``/media/...`` redirects to the bucket (the CDN serves the
bytes); without it (staging) the API serves the cached copy. Without ``MEDIA_BUCKET``
(local runs, tests) the folders are the store.

Keys: ``<kind>/<path under that kind's folder>``, the same as the URL path after ``/media/``.
"""
from __future__ import annotations

import logging
import mimetypes
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, unquote

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from lfd_media import Cache, MediaConfig, MediaStore
from lfd_media.fastapi import media_router
from lfd_media.optimize import webp_name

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


def write_file(path: Path, data: bytes) -> Path:
    """Store ``data`` at ``path``: the bucket first (raises when that fails), then the cache."""
    store = get_media()
    key = key_for_path(path)
    if store.uses_bucket and key is not None:
        store.put(key, data)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def delete_file(path: Path) -> bool:
    """Delete ``path`` from the bucket and the cache. True when the cache had it."""
    store = get_media()
    key = key_for_path(path)
    if store.uses_bucket and key is not None:
        store.delete(key)
    path = Path(path)
    if not path.is_file():
        return False
    path.unlink()
    return True


REFRESH_SECONDS = 300
_ready = threading.Event()


def refresh_cache() -> dict[str, int]:
    """Make the cached folders match the bucket: download new or newer keys, drop the rest."""
    store = get_media()
    counts = {"downloaded": 0, "kept": 0, "removed": 0, "failed": 0}
    if not store.uses_bucket:
        return counts
    started = time.time()
    for kind, root in media_roots().items():
        remote = dict(store.list(kind + "/"))
        local = {f"{kind}/{p.relative_to(root).as_posix()}": p for p in root.rglob("*") if p.is_file()} if root.is_dir() else {}
        fetch = []
        for key, modified in remote.items():
            path = local.get(key)
            if path is not None and (modified is None or modified.timestamp() <= path.stat().st_mtime):
                counts["kept"] += 1
            else:
                fetch.append((key, modified))

        def download(item: tuple[str, datetime | None], root: Path = root, kind: str = kind) -> bool:
            key, modified = item
            data = store.get(key)
            if data is None:
                return False
            path = root / key[len(kind) + 1:]
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.name + ".part")
            tmp.write_bytes(data)
            os.replace(tmp, path)
            if modified is not None:
                os.utime(path, (modified.timestamp(), modified.timestamp()))
            return True

        with ThreadPoolExecutor(max_workers=16) as pool:
            for ok in pool.map(download, fetch):
                counts["downloaded" if ok else "failed"] += 1
        for key, path in local.items():
            # A file written after this round listed the bucket is newer than the listing.
            if key not in remote and path.is_file() and path.stat().st_mtime < started:
                path.unlink(missing_ok=True)
                counts["removed"] += 1
    if any(counts[k] for k in ("downloaded", "removed", "failed")):
        logger.info("media cache: %s", counts)
    return counts


def _refresh_loop() -> None:
    while True:
        try:
            refresh_cache()
        except Exception:  # noqa: BLE001 - the next round retries
            logger.warning("media cache refresh failed", exc_info=True)
        _ready.set()
        time.sleep(REFRESH_SECONDS)


def start_cache(wait_seconds: float = 240) -> None:
    """Fill the cache from the bucket (waits for the first round, so a fresh container
    starts serving with its images), then keep it current in the background."""
    if not get_media().uses_bucket:
        return
    threading.Thread(target=_refresh_loop, name="media-cache", daemon=True).start()
    if not _ready.wait(wait_seconds):
        logger.warning("media cache still filling after %ss; serving meanwhile", wait_seconds)


# Card art and profile photos were stored as PNG/JPEG before the media standard
# (lfd_media.optimize): app builds and stored URLs may still ask for those names.
_CONVERTED_SUFFIXES = (".png", ".jpg", ".jpeg")
# Python 3.11's mimetypes has no .webp: the cached copies would go out as octet-stream.
mimetypes.add_type("image/webp", ".webp")


def converted_media_path(url_path: str) -> str | None:
    """``/media/<kind>/X.png`` -> ``/media/<kind>/X.webp`` when the cache has the WebP.

    The API serves every ``/media`` URL the app has (the database stores API URLs), so old
    PNG/JPEG links keep working once their file is converted, even after it is deleted.
    """
    if not url_path.startswith("/media/") or not url_path.lower().endswith(_CONVERTED_SUFFIXES):
        return None
    kind, _, rest = unquote(url_path[len("/media/"):]).partition("/")
    root = media_roots().get(kind)
    if root is None or not rest:
        return None
    try:
        name = MediaStore.clean_key(rest)
    except ValueError:
        return None
    converted = webp_name(name)
    if not (root / converted).is_file():
        return None
    return f"/media/{kind}/{quote(converted)}"


def mount_media(app: FastAPI) -> None:
    """``/media/<kind>/...``: the bucket's public URL when set, else the volume.

    A PNG/JPEG name whose WebP is stored redirects to the WebP (see converted_media_path).
    """
    store = get_media()

    @app.middleware("http")
    async def redirect_converted_media(request: Request, call_next):
        target = converted_media_path(request.url.path) if request.method in ("GET", "HEAD") else None
        if target is None:
            return await call_next(request)
        query = request.url.query
        return RedirectResponse(target + (f"?{query}" if query else ""), status_code=301,
                                headers={"Cache-Control": Cache.PERMANENT})

    for kind, root in media_roots().items():
        if store.config.public_url:
            app.include_router(media_router(store, f"/media/{kind}", f"{kind}/"))
        else:
            root.mkdir(parents=True, exist_ok=True)
            app.mount(f"/media/{kind}", StaticFiles(directory=str(root)), name=f"{kind}-images")

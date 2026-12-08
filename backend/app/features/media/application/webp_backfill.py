"""Convert media stored before the media standard (PNG card art, JPEG profile photos) to WebP.

learnfromdata shared/media/SPEC.md "Formats": images are WebP q85 (``lfd_media.optimize``),
named like the file they came from (``Original/T rex.png`` -> ``Original/T rex.webp``).
Run once per environment (``scripts/convert_media_to_webp.py``):

1. Every ``.png``/``.jpg``/``.jpeg`` in the bucket gets its ``.webp`` beside it (an album
   thumb too where a card has none).
2. Database URLs that name a converted file (``main_image_url`` of the four catalogs,
   ``user.image_url``) are pointed at the WebP, with a new ``?v=`` content hash.
3. ``delete_originals``: a PNG/JPEG whose WebP was already stored before this run is deleted.
   Old links keep working through the API, which redirects a PNG/JPEG name to its WebP
   (``app.core.media.converted_media_path``), once the API's cache has the WebP (5 min).
   So delete in a second run, after the API with that redirect is deployed.

Idempotent: what is converted is skipped, URLs already on WebP stay as they are.
"""

from __future__ import annotations

import hashlib
import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from lfd_media.optimize import image_webp, thumbnail_webp, webp_name
from sqlmodel import Session, col, select

from app.core.media import delete_file, get_media, media_roots, write_file
from app.features.media.application.curated_images.album_thumb import ALBUM_DIR_NAME, album_relative_path_for
from app.features.media.application.curated_images.common import CONVERTED_IMAGE_EXTENSIONS

logger = logging.getLogger(__name__)

CURATED_KINDS = ("dinosaurs", "fossils", "site-types", "tools")


@dataclass
class BackfillSummary:
    originals: int = 0  # PNG/JPEG files in the bucket
    converted: int = 0
    already_webp: int = 0
    failed: list[str] = field(default_factory=list)
    albums_written: int = 0
    deleted: int = 0
    kept_originals: int = 0  # converted in this run: deleted by a later --delete-originals run
    db_updated: dict[str, int] = field(default_factory=dict)
    db_missing_webp: list[str] = field(default_factory=list)
    bytes_before: int = 0
    bytes_after: int = 0


def content_version(data: bytes) -> str:
    """The ``?v=`` of a curated URL (same as ``common.file_content_version``)."""
    return hashlib.md5(data).hexdigest()[:12]


def _is_original(key: str) -> bool:
    return Path(key).suffix.lower() in CONVERTED_IMAGE_EXTENSIONS and f"/{ALBUM_DIR_NAME}/" not in key


def _album_key(kind: str, rel: str) -> str | None:
    if kind not in CURATED_KINDS or len(rel.split("/")) != 2:
        return None
    return f"{kind}/{album_relative_path_for(rel)}"


def convert_bucket(*, dry_run: bool, delete_originals: bool, workers: int = 2) -> tuple[BackfillSummary, dict[str, str]]:
    """Steps 1 and 3. Returns the summary and ``webp key -> content version`` of the WebPs."""
    store = get_media()
    roots = media_roots()
    summary = BackfillSummary()
    versions: dict[str, str] = {}
    jobs: list[tuple[str, str, str, bool, bool]] = []  # (kind, original rel, webp rel, needs webp, needs album)
    deletions: list[tuple[str, str]] = []

    for kind in roots:
        keys = {key for key, _ in store.list(kind + "/")}
        for key in sorted(k for k in keys if _is_original(k)):
            summary.originals += 1
            rel = key[len(kind) + 1:]
            webp_rel = webp_name(rel)
            album = _album_key(kind, rel)
            album_missing = album is not None and album not in keys
            if f"{kind}/{webp_rel}" in keys:
                summary.already_webp += 1
                if album_missing:
                    jobs.append((kind, rel, webp_rel, False, True))
                if delete_originals:
                    deletions.append((kind, rel))
                continue
            jobs.append((kind, rel, webp_rel, True, album_missing))
            if delete_originals:
                summary.kept_originals += 1

    def convert(job: tuple[str, str, str, bool, bool]) -> tuple[str, str, int, int, bool]:
        kind, rel, webp_rel, needs_webp, album_missing = job
        key, webp_key = f"{kind}/{rel}", f"{kind}/{webp_rel}"
        data = store.get(key)
        if data is None:
            raise RuntimeError(f"{key} is gone")
        root = roots[kind]
        webp = image_webp(data) if needs_webp else store.get(webp_key)
        if webp is None:
            raise RuntimeError(f"{webp_key} is gone")
        if needs_webp:
            write_file(root / webp_rel, webp)
        if album_missing:
            write_file(root / album_relative_path_for(rel), thumbnail_webp(data))
        return webp_key, content_version(webp), len(data), len(webp) if needs_webp else 0, album_missing

    if dry_run:
        for kind, _, webp_rel, needs_webp, album_missing in jobs:
            versions[f"{kind}/{webp_rel}"] = "dry-run"
            summary.converted += int(needs_webp)
            summary.albums_written += int(album_missing)
    else:
        done = 0
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            futures = {pool.submit(convert, job): job for job in jobs}
            for future, job in futures.items():
                kind, rel = job[0], job[1]
                try:
                    webp_key, version, before, after, album_written = future.result()
                except Exception as exc:  # noqa: BLE001 - logged, the rest go on
                    summary.failed.append(f"{kind}/{rel}: {exc}")
                    logger.warning("convert %s/%s failed: %s", kind, rel, exc)
                    continue
                versions[webp_key] = version
                if after:
                    summary.converted += 1
                    summary.bytes_before += before
                    summary.bytes_after += after
                summary.albums_written += int(album_written)
                done += 1
                if done % 25 == 0:
                    logger.info("converted %d/%d", done, len(jobs))

    for kind, rel in deletions:
        logger.info("%s %s/%s", "Would delete" if dry_run else "Delete", kind, rel)
        if not dry_run:
            delete_file(roots[kind] / rel)
        summary.deleted += 1
    return summary, versions


def _url_tables() -> list[tuple[str, Any, Any]]:
    from app.features.accounts.public import User
    from app.features.sites.public import SiteType
    from app.features.specimens.public import DinosaurType, Fossil
    from app.features.tools.public import ToolType

    return [
        ("dinosaur_type", DinosaurType, DinosaurType.main_image_url),
        ("fossil", Fossil, Fossil.main_image_url),
        ("site_type", SiteType, SiteType.main_image_url),
        ("tool_type", ToolType, ToolType.main_image_url),
        ("user", User, User.image_url),
    ]


def converted_url(url: str, version_of) -> str | None:
    """``https://api/media/tools/Original/Acid%20Bath.png?v=old`` -> ``...Acid%20Bath.webp?v=new``.

    ``version_of(webp key)`` is the WebP's content version, or None when it is not stored
    (then the URL stays). Only the API's ``/media/<kind>/`` URLs change.
    """
    path, sep, query = url.partition("?")
    marker = path.find("/media/")
    if marker < 0:
        return None
    suffix = Path(path).suffix
    if suffix.lower() not in CONVERTED_IMAGE_EXTENSIONS:
        return None
    kind, _, rel = unquote(path[marker + len("/media/"):]).partition("/")
    if kind not in media_roots() or not rel:
        return None
    version = version_of(f"{kind}/{webp_name(rel)}")
    if version is None:
        return None
    new_path = path[: -len(suffix)] + ".webp"
    if not sep:
        return new_path
    params = [p for p in query.split("&") if p and not p.startswith("v=")]
    if any(p.startswith("v=") for p in query.split("&")):
        params.insert(0, f"v={version}")
    return new_path + ("?" + "&".join(params) if params else "")


def update_database_urls(session: Session, versions: dict[str, str], *, dry_run: bool, summary: BackfillSummary) -> None:
    """Step 2: point stored URLs at the WebPs (``versions``: webp key -> content version)."""
    store = get_media()
    keys = {key for kind in media_roots() for key, _ in store.list(kind + "/")}

    def version_of(webp_key: str) -> str | None:
        if webp_key in versions:
            return versions[webp_key]
        if webp_key not in keys:
            return None
        data = None if dry_run else store.get(webp_key)
        versions[webp_key] = content_version(data) if data is not None else "dry-run"
        return versions[webp_key]

    for table, model, column in _url_tables():
        updated = 0
        rows = session.exec(select(model).where(col(column).contains("/media/"))).all()
        for row in rows:
            url = getattr(row, column.key)
            new = converted_url(url, version_of)
            if new is None:
                if Path(url.partition("?")[0]).suffix.lower() in CONVERTED_IMAGE_EXTENSIONS:
                    summary.db_missing_webp.append(f"{table}: {url}")
                continue
            if new == url:
                continue
            if not dry_run:
                setattr(row, column.key, new)
                session.add(row)
            updated += 1
        summary.db_updated[table] = updated
    if not dry_run:
        session.commit()


def run_backfill(*, dry_run: bool, delete_originals: bool, workers: int = 2) -> BackfillSummary:
    from app.core.database import engine

    summary, versions = convert_bucket(dry_run=dry_run, delete_originals=delete_originals, workers=workers)
    with Session(engine) as session:
        update_database_urls(session, versions, dry_run=dry_run, summary=summary)
    return summary

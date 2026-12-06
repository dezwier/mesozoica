"""Upload one kind of curated card image (dinosaur, fossil, site type, tool) to Railway and
point each catalog row's main_image_url at its latest version.

Each `scripts/sync_*_images.py` describes its kind with a `CuratedImageKind`: how files match
rows, where the latest file of a match or row is, and its upload settings.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Hashable, Optional

from sqlmodel import Session

from app.core.database import engine
from app.crons.railway_guard import require_railway_database
from app.features.media.application.curated_images.album_thumb import sync_album_thumb_for_image
from app.features.media.application.curated_images.common import needs_curated_image_resync
from app.features.media.application.curated_images.sync_prune import sync_meta_and_prune_remote

logger = logging.getLogger(__name__)

Latest = Optional[tuple[str, Path]]  # (relative path, local file)


@dataclass(frozen=True)
class CuratedImageKind:
    label: str  # "dinosaur": used in log lines
    media_path: str  # CURATED_MEDIA_PATH of the kind's image service
    sync_secret: Callable[[], str | None]
    source_dir: Callable[[], Path]
    public_base_url: Callable[[], str]
    load_rows: Callable[[Session], list[Any]]
    # (matches, unmatched files) for the rows; a match has .path and .relative_path
    match_files: Callable[[list[Any], Path], tuple[list[Any], list[Path]]]
    match_key: Callable[[Any], Hashable]
    row_key: Callable[[Any], Hashable]
    row_for_match: Callable[[Session, list[Any], Any], Any]
    latest_for_match: Callable[[Any, Path], Latest]
    latest_for_row: Callable[[Any, Path], Latest]
    upload: Callable[..., Any]
    build_url: Callable[..., str]
    file_version: Callable[[Path], str]
    is_curated_url: Callable[[str | None], bool]
    admin_upload_path: str
    sync_header_name: str
    sync_secret_env_var: str


def run_curated_image_sync(kind: CuratedImageKind, *, dry_run: bool = False, overwrite: bool = False) -> int:
    if not dry_run:
        require_railway_database()

    source_dir = kind.source_dir()
    public_base_url = kind.public_base_url()
    sync_secret = kind.sync_secret()

    with Session(engine) as session:
        rows = kind.load_rows(session)
        matched, unmatched_files = kind.match_files(rows, source_dir)
        if not matched:
            logger.warning("No %s image files found in %s", kind.label, source_dir)

        uploaded = album_uploaded = updated = cleared = skipped = 0
        matched_keys = {kind.match_key(match) for match in matched}

        for match in matched:
            row = kind.row_for_match(session, rows, match)
            # Compare the remote copy's age only for the kind's latest file.
            latest = kind.latest_for_match(match, source_dir)
            is_latest = latest is not None and latest[0] == match.relative_path
            if needs_curated_image_resync(
                overwrite=overwrite,
                local_path=match.path,
                main_image_url=row.main_image_url if row is not None and is_latest else None,
                public_base_url=public_base_url,
                filename=match.relative_path,
                curated_media_path=kind.media_path,
            ):
                logger.info("%s %s", "Would upload" if dry_run else "Upload", match.relative_path)
                if not dry_run:
                    kind.upload(
                        local_path=match.path,
                        remote_filename=match.relative_path,
                        public_base_url=public_base_url,
                        sync_secret=sync_secret,
                    )
                uploaded += 1
            else:
                skipped += 1

            if sync_album_thumb_for_image(
                local_full_path=match.path,
                full_relative_path=match.relative_path,
                public_base_url=public_base_url,
                curated_media_path=kind.media_path,
                sync_secret=sync_secret,
                upload_file=kind.upload,
                overwrite=overwrite,
                dry_run=dry_run,
            ):
                album_uploaded += 1

        # Point main_image_url at the latest version; clear it where no file is left.
        for row in rows:
            if kind.row_key(row) not in matched_keys:
                if kind.is_curated_url(row.main_image_url):
                    if not dry_run:
                        row.main_image_url = None
                        session.add(row)
                    cleared += 1
                continue
            latest = kind.latest_for_row(row, source_dir)
            if latest is None:
                continue
            relative_path, local_path = latest
            public_url = kind.build_url(public_base_url, relative_path, version=kind.file_version(local_path))
            if row.main_image_url == public_url:
                continue
            if not dry_run:
                row.main_image_url = public_url
                session.add(row)
            updated += 1

        if not dry_run:
            session.commit()

        if unmatched_files:
            logger.warning(
                "Unmatched local files (no %s match): %s",
                kind.label,
                ", ".join(path.name for path in unmatched_files),
            )
        logger.info(
            "Summary: %d matched, %d uploaded, %d album_uploaded, %d db_updated, "
            "%d cleared, %d skipped, %d unmatched files",
            len(matched), uploaded, album_uploaded, updated, cleared, skipped, len(unmatched_files),
        )

    sync_meta_and_prune_remote(
        root=source_dir,
        public_base_url=public_base_url,
        sync_secret=sync_secret,
        admin_upload_path=kind.admin_upload_path,
        sync_header_name=kind.sync_header_name,
        sync_secret_env_var=kind.sync_secret_env_var,
        upload_file=kind.upload,
        dry_run=dry_run,
    )
    return 0


def main(run: Callable[..., int], *, label: str) -> None:
    """The scripts' command line: --dry-run, --overwrite."""
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(description=f"Sync curated {label} card images to Railway volume and database.")
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Preview matches without uploading files or updating the database.",
    )
    parser.add_argument(
        "--overwrite", action="store_true",
        help="Replace images already on Railway. Default: upload only missing images.",
    )
    args = parser.parse_args()
    try:
        raise SystemExit(run(dry_run=args.dry_run, overwrite=args.overwrite))
    except Exception as exc:
        logger.error("%s", exc)
        raise SystemExit(1) from exc


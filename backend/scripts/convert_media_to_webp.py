"""Convert the stored PNG card art and JPEG profile photos to the standard WebP.

See app/features/media/application/webp_backfill.py. Run on Railway's api service (the only
one with the bucket's MEDIA_* variables; it also refreshes that API's media cache), dry run first:

  railway ssh -p <project> -e <env> -s api -- "cd /app && python -m scripts.convert_media_to_webp --dry-run"
  railway ssh ... -- "cd /app && nohup python -m scripts.convert_media_to_webp > /tmp/webp.log 2>&1 &"
  # later, once the API with the PNG -> WebP redirect runs (and 5 minutes after the run above):
  railway ssh ... -- "cd /app && python -m scripts.convert_media_to_webp --delete-originals"
"""

from __future__ import annotations

import argparse
import logging

from app.core.media import get_media
from app.crons.railway_guard import require_railway_database
from app.features.media.application.webp_backfill import run_backfill

logger = logging.getLogger("convert_media_to_webp")


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert stored PNG/JPEG media to WebP and repoint stored URLs.")
    parser.add_argument("--dry-run", action="store_true", help="Count what would change; write nothing.")
    parser.add_argument(
        "--delete-originals", action="store_true",
        help="Also delete each PNG/JPEG whose WebP was stored before this run (old links redirect to the WebP).",
    )
    parser.add_argument("--workers", type=int, default=2, help="Images converted at once (default 2).")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    for noisy in ("botocore", "boto3", "urllib3", "httpx"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    if not args.dry_run:
        require_railway_database()
    if not get_media().uses_bucket:
        logger.error("No media bucket configured (MEDIA_BUCKET...): run this on the api service")
        return 2

    s = run_backfill(dry_run=args.dry_run, delete_originals=args.delete_originals, workers=args.workers)
    verb = "would " if args.dry_run else ""
    logger.info("PNG/JPEG originals in the bucket: %d (WebP already stored: %d)", s.originals, s.already_webp)
    logger.info("%sconvert: %d, %swrite album thumbs: %d, failed: %d", verb, s.converted, verb, s.albums_written, len(s.failed))
    if s.bytes_before:
        logger.info("bytes: %.1f MB -> %.1f MB (%.1fx smaller)",
                    s.bytes_before / 1e6, s.bytes_after / 1e6, s.bytes_before / max(1, s.bytes_after))
    logger.info("database URLs %s: %s", "to update" if args.dry_run else "updated", s.db_updated)
    if args.delete_originals:
        logger.info("originals %s: %d (converted this run, delete in a later run: %d)",
                    "to delete" if args.dry_run else "deleted", s.deleted, s.kept_originals)
    for line in s.failed:
        logger.warning("failed: %s", line)
    for line in s.db_missing_webp:
        logger.warning("URL without a stored WebP (left as is): %s", line)
    return 1 if s.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

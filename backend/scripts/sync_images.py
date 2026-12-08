"""Upload one kind of curated card image to Railway and update main_image_url (see
app/features/media/application/curated_images/sync_run.py).

  python -m scripts.sync_images dinosaur|fossil|site_type|tool [--dry-run] [--overwrite]
"""

from __future__ import annotations

import sys

from app.features.media.application.curated_images.sync_run import main, run_curated_image_sync
from app.features.media.application.image_kinds import IMAGE_KINDS


def run_sync(kind_name: str, *, dry_run: bool = False, overwrite: bool = False) -> int:
    return run_curated_image_sync(IMAGE_KINDS[kind_name].sync, dry_run=dry_run, overwrite=overwrite)


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in IMAGE_KINDS:
        raise SystemExit(f"usage: python -m scripts.sync_images {{{'|'.join(IMAGE_KINDS)}}} [--dry-run] [--overwrite]")
    name = sys.argv.pop(1)
    main(lambda **kwargs: run_sync(name, **kwargs), label=IMAGE_KINDS[name].noun)

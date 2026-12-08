"""Curated card image generation jobs: `<kind>_image_generate` for each kind in the registry.

Run manually:
  python -m app.crons.runner --job dinosaur_image_generate --version Original
  python -m app.crons.runner --job fossil_image_generate --version "Summer 26" --max-items 10
  python -m app.crons.runner --job site_type_image_generate --version Original --site-types 5 18 20 --dry-run
  python -m app.crons.runner --job tool_image_generate --version Original --tools "Orbit Survey" --dry-run
"""

from __future__ import annotations

import os
from typing import Any

from sqlmodel import Session

from app.core.config import settings
from app.core.database import engine
from app.features.media.application.image_kinds import IMAGE_KINDS, generate_images
from app.features.media.infrastructure.image_generation.batch_types import generate_exit_code


def run_generate_job(
    kind_name: str,
    *,
    dry_run: bool = False,
    max_items: int | None = None,
    only: list[Any] | None = None,
    version: str,
) -> int:
    kind = IMAGE_KINDS[kind_name]
    env = os.getenv("ENVIRONMENT", "production").strip().lower()
    if env not in ("development", "dev", "local") and not settings.openai_api_key.strip():
        raise RuntimeError(
            "OPENAI_API_KEY environment variable is required in production "
            f"for {kind.noun} image generation."
        )
    with Session(engine) as session:
        summary = generate_images(
            kind, session, dry_run=dry_run, max_items=max_items, only=only, version=version
        )
    return generate_exit_code(summary)

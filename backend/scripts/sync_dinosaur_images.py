"""Upload curated dinosaur card images to Railway and update main_image_url (see
app/features/media/application/curated_images/sync_run.py)."""

from __future__ import annotations

from sqlmodel import select

from app.core.config import settings
from app.features.media.application.curated_images.sync_run import (
    CuratedImageKind,
    main,
    run_curated_image_sync,
)
from app.models.dinosaur_type import DinosaurType
from app.services.dinosaur_image_service.sync import (
    CURATED_MEDIA_PATH,
    build_curated_image_url,
    catalog_relative_path_for_dinosaur,
    collect_versioned_matches,
    file_content_version,
    is_curated_image_url,
    latest_relative_path_for_dinosaur,
    resolve_local_source_dir_for_sync,
    resolve_public_base_url_for_sync,
    upload_file_to_railway,
)

KIND = CuratedImageKind(
    label="dinosaur",
    media_path=CURATED_MEDIA_PATH,
    sync_secret=lambda: settings.dinosaur_image_sync_secret,
    source_dir=resolve_local_source_dir_for_sync,
    public_base_url=resolve_public_base_url_for_sync,
    load_rows=lambda session: list(session.exec(select(DinosaurType)).all()),
    match_files=lambda rows, root: collect_versioned_matches({row.name for row in rows}),
    match_key=lambda match: match.dinosaur_name,
    row_key=lambda row: row.name,
    row_for_match=lambda session, rows, match: next((r for r in rows if r.name == match.dinosaur_name), None),
    latest_for_match=lambda match, root: latest_relative_path_for_dinosaur(dinosaur_name=match.dinosaur_name, root=root),
    latest_for_row=lambda row, root: catalog_relative_path_for_dinosaur(dinosaur_name=row.name, root=root),
    upload=lambda **kwargs: upload_file_to_railway(**kwargs),  # looked up per call (tests patch it)
    build_url=build_curated_image_url,
    file_version=file_content_version,
    is_curated_url=is_curated_image_url,
    admin_upload_path="/api/v1/admin/dinosaur-images",
    sync_header_name="X-Dinosaur-Image-Sync-Key",
    sync_secret_env_var="DINOSAUR_IMAGE_SYNC_SECRET",
)

def run_sync(*, dry_run: bool = False, overwrite: bool = False) -> int:
    return run_curated_image_sync(KIND, dry_run=dry_run, overwrite=overwrite)


if __name__ == "__main__":
    main(run_sync, label="dinosaur")

"""Upload curated fossil card images to Railway and update main_image_url (see
app/features/media/application/curated_images/sync_run.py)."""

from __future__ import annotations

from sqlmodel import select

from app.core.config import settings
from app.features.media.application.curated_images.sync_run import (
    CuratedImageKind,
    main,
    run_curated_image_sync,
)
from app.models.fossil import Fossil
from app.services.fossil_image_service.sync import (
    CURATED_MEDIA_PATH,
    build_curated_image_url,
    file_content_version,
    is_curated_image_url,
    latest_relative_path_for_fossil,
    match_image_files,
    resolve_local_source_dir_for_sync,
    resolve_public_base_url_for_sync,
    scan_fossil_image_files,
    upload_file_to_railway,
)


def _match_files(rows, root):
    files = scan_fossil_image_files(root)
    return match_image_files(files, {row.id for row in rows}) if files else ([], [])


KIND = CuratedImageKind(
    label="fossil",
    media_path=CURATED_MEDIA_PATH,
    sync_secret=lambda: settings.fossil_image_sync_secret,
    source_dir=resolve_local_source_dir_for_sync,
    public_base_url=resolve_public_base_url_for_sync,
    load_rows=lambda session: list(session.exec(select(Fossil)).all()),
    match_files=_match_files,
    match_key=lambda match: match.fossil_id,
    row_key=lambda row: row.id,
    row_for_match=lambda session, rows, match: session.get(Fossil, match.fossil_id),
    latest_for_match=lambda match, root: latest_relative_path_for_fossil(root, match.fossil_id),
    latest_for_row=lambda row, root: latest_relative_path_for_fossil(root, int(row.id)),
    upload=lambda **kwargs: upload_file_to_railway(**kwargs),  # looked up per call (tests patch it)
    build_url=build_curated_image_url,
    file_version=file_content_version,
    is_curated_url=is_curated_image_url,
    admin_upload_path="/api/v1/admin/fossil-images",
    sync_header_name="X-Fossil-Image-Sync-Key",
    sync_secret_env_var="FOSSIL_IMAGE_SYNC_SECRET",
)

def run_sync(*, dry_run: bool = False, overwrite: bool = False) -> int:
    return run_curated_image_sync(KIND, dry_run=dry_run, overwrite=overwrite)


if __name__ == "__main__":
    main(run_sync, label="fossil")

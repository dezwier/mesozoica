"""Upload curated site-type card images to Railway and update main_image_url (see
app/features/media/application/curated_images/sync_run.py)."""

from __future__ import annotations

from sqlmodel import select

from app.core.config import settings
from app.features.media.application.curated_images.sync_run import (
    CuratedImageKind,
    main,
    run_curated_image_sync,
)
from app.models.site_type import SiteType
from app.services.site_type_image_service.sync import (
    CURATED_MEDIA_PATH,
    build_curated_image_url,
    collect_versioned_matches,
    file_content_version,
    is_curated_image_url,
    latest_relative_path_for_site_type,
    resolve_local_source_dir_for_sync,
    resolve_public_base_url_for_sync,
    site_type_image_key,
    upload_file_to_railway,
)

KIND = CuratedImageKind(
    label="site-type",
    media_path=CURATED_MEDIA_PATH,
    sync_secret=lambda: settings.site_type_image_sync_secret,
    source_dir=resolve_local_source_dir_for_sync,
    public_base_url=resolve_public_base_url_for_sync,
    load_rows=lambda session: list(session.exec(select(SiteType)).all()),
    match_files=lambda rows, root: collect_versioned_matches(rows),
    match_key=lambda match: site_type_image_key(period=match.period, rock_type=match.rock_type),
    row_key=lambda row: site_type_image_key(period=row.period, rock_type=row.rock_type),
    row_for_match=lambda session, rows, match: session.get(SiteType, match.site_type_id),
    latest_for_match=lambda match, root: latest_relative_path_for_site_type(
        period=match.period, rock_type=match.rock_type, root=root
    ),
    latest_for_row=lambda row, root: latest_relative_path_for_site_type(
        period=row.period, rock_type=row.rock_type, root=root
    ),
    upload=lambda **kwargs: upload_file_to_railway(**kwargs),  # looked up per call (tests patch it)
    build_url=build_curated_image_url,
    file_version=file_content_version,
    is_curated_url=is_curated_image_url,
    admin_upload_path="/api/v1/admin/site-type-images",
    sync_header_name="X-Site-Type-Image-Sync-Key",
    sync_secret_env_var="SITE_TYPE_IMAGE_SYNC_SECRET",
)

def run_sync(*, dry_run: bool = False, overwrite: bool = False) -> int:
    return run_curated_image_sync(KIND, dry_run=dry_run, overwrite=overwrite)


if __name__ == "__main__":
    main(run_sync, label="site-type")

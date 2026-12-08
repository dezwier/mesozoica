"""Admin collect helper: spawn a dinosaur occurrence and record a collection role."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlmodel import Session

from app.core.exceptions import NotFoundError, ValidationError
from app.features.media.public import (
    bundled_version_meta_dir,
    dinosaur_image_version_for_created_at,
    is_version_dir_name,
    load_image_versions,
    merge_image_versions,
    normalize_version_name,
)
from app.features.specimens.application.dinosaurs.list import DinosaurListRow, dinosaur_to_summary
from app.features.specimens.models.dinosaur import Dinosaur
from app.features.specimens.models.dinosaur_type import DinosaurType
from app.features.specimens.models.user_dinosaur import (
    DINOSAUR_STATUS_HIDDEN,
    DINOSAUR_STATUSES,
    ROLE_TO_STATUS,
    UserDinosaur,
)

_STATUS_TO_ROLE: dict[str, str] = {
    status: role for role, status in ROLE_TO_STATUS.items()
}

_COLLECT_STATUSES = tuple(
    status for status in DINOSAUR_STATUSES if status != DINOSAUR_STATUS_HIDDEN
)


def dinosaur_image_run_dates() -> dict[str, datetime]:
    """Curated dinosaur image version name → meta ``run_date``.

    Storage folders win over the bundled metas shipped with the app, matching
    how occurrence versions are chosen.
    """
    from app.core.config import settings

    versions = merge_image_versions(
        settings.resolved_dinosaur_images_dir,
        bundled_version_meta_dir("dinosaurs"),
    )
    return {v.name: v.run_date for v in versions if v.run_date is not None}


def list_dinosaur_image_versions() -> list[dict[str, str | None]]:
    """Available curated dinosaur image version folders for admin collect UI."""
    from app.core.config import settings

    versions = load_image_versions(settings.resolved_dinosaur_images_dir)
    ordered = sorted(
        versions,
        key=lambda v: (
            v.run_date is not None,
            v.run_date or datetime.min.replace(tzinfo=timezone.utc),
            v.name.lower(),
        ),
        reverse=True,
    )
    return [
        {
            "name": v.name,
            "run_date": v.run_date.isoformat() if v.run_date else None,
        }
        for v in ordered
    ]


def _resolve_collect_version(version: str | None, *, created_at: datetime) -> str:
    from app.core.config import settings

    if version is None or not str(version).strip():
        return dinosaur_image_version_for_created_at(created_at)
    name = normalize_version_name(version)
    root = settings.resolved_dinosaur_images_dir
    known = {v.name for v in load_image_versions(root)}
    if known and name not in known:
        raise ValidationError(
            f"Unknown dinosaur image version {name!r}; available: {sorted(known)}"
        )
    if not is_version_dir_name(name):
        raise ValidationError(f"Invalid dinosaur image version {name!r}")
    return name


def collect_dinosaur_for_user(
    session: Session,
    *,
    user_id: int,
    dinosaur_type_id: int,
    status: str,
    version: str | None = None,
):
    """Always create a new dinosaur occurrence + user_dinosaur role.

    Admins may collect duplicates of the same type. ``status`` must be a
    collection role status (modelled / reconstructed), not hidden.
    """
    normalized = (status or "").strip().lower()
    if normalized not in _COLLECT_STATUSES:
        raise ValidationError(
            f"status must be one of: {', '.join(_COLLECT_STATUSES)}"
        )

    dino_type = session.get(DinosaurType, dinosaur_type_id)
    if dino_type is None:
        raise NotFoundError(f"DinosaurType {dinosaur_type_id} not found")

    now = datetime.now(timezone.utc)
    image_version = _resolve_collect_version(version, created_at=now)

    occurrence = Dinosaur(
        dinosaur_type_id=dinosaur_type_id,
        version=image_version,
        created_at=now,
    )
    session.add(occurrence)
    session.flush()

    session.add(
        UserDinosaur(
            user_id=user_id,
            dinosaur_id=int(occurrence.id),
            role=_STATUS_TO_ROLE[normalized],
            timestamp=now,
        )
    )
    session.commit()
    session.refresh(occurrence)

    return dinosaur_to_summary(
        DinosaurListRow(
            dinosaur_type=dino_type,
            occurrence_id=int(occurrence.id),
            created_at=occurrence.created_at,
            image_version=image_version,
        ),
        viewer_status=normalized,
    )

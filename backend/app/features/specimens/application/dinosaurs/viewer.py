"""What the signed-in viewer owns of the dinosaur types on a card list."""

from __future__ import annotations

from datetime import datetime

from sqlmodel import Session, col, select

from app.features.media.public import resolve_dinosaur_card_image_url
from app.features.specimens.application.dinosaurs.list import (
    _SKIP_ARTICLE_TEXT,
    _image_run_date_for,
)
from app.features.specimens.models.dinosaur import Dinosaur
from app.features.specimens.models.dinosaur_type import DinosaurType
from app.features.specimens.models.user_dinosaur import UserDinosaur, role_to_status


def owned_occurrences_for_types(
    session: Session,
    *,
    type_ids: list[int],
    viewer_user_id: int | None,
    image_run_dates: dict[str, datetime] | None = None,
) -> dict[int, list]:
    """Owned occurrence thumbs keyed by dinosaur type id for the viewer."""
    from app.features.media.public import ORIGINAL_VERSION
    from app.features.specimens.schemas.dinosaur import OwnedOccurrenceThumb

    if viewer_user_id is None or not type_ids:
        return {}

    from app.features.specimens.application.dinosaurs.collect import (
        dinosaur_image_run_dates,
    )

    run_dates = (
        image_run_dates
        if image_run_dates is not None
        else dinosaur_image_run_dates()
    )

    # Distinct occurrences the viewer has any user_dinosaur link for.
    rows = session.exec(
        select(Dinosaur, DinosaurType)
        .join(DinosaurType, col(DinosaurType.id) == col(Dinosaur.dinosaur_type_id))
        .join(UserDinosaur, col(UserDinosaur.dinosaur_id) == col(Dinosaur.id))
        .where(
            col(UserDinosaur.user_id) == viewer_user_id,
            col(Dinosaur.dinosaur_type_id).in_(type_ids),
        )
        .order_by(col(Dinosaur.created_at).asc(), col(Dinosaur.id).asc())
        .options(*_SKIP_ARTICLE_TEXT)
    ).all()

    result: dict[int, list[OwnedOccurrenceThumb]] = {tid: [] for tid in type_ids}
    seen_occurrence_ids: set[int] = set()
    for occurrence, dino_type in rows:
        occ_id = int(occurrence.id)
        if occ_id in seen_occurrence_ids:
            continue
        seen_occurrence_ids.add(occ_id)
        type_id = int(occurrence.dinosaur_type_id)
        version = (occurrence.version or ORIGINAL_VERSION).strip() or ORIGINAL_VERSION
        result.setdefault(type_id, []).append(
            OwnedOccurrenceThumb(
                id=occ_id,
                version=version,
                main_image_url=resolve_dinosaur_card_image_url(
                    dinosaur_name=dino_type.name,
                    version=version,
                    fallback_url=dino_type.main_image_url,
                ),
                created_at=occurrence.created_at,
                image_run_date=_image_run_date_for(run_dates, version),
            )
        )
    return result


def viewer_statuses_for_types(
    session: Session,
    *,
    type_ids: list[int],
    viewer_user_id: int | None,
) -> dict[int, str]:
    """Latest user_dinosaur status per dinosaur type for the viewer."""
    if viewer_user_id is None or not type_ids:
        return {}
    links = session.exec(
        select(UserDinosaur, Dinosaur.dinosaur_type_id)
        .join(Dinosaur, col(Dinosaur.id) == col(UserDinosaur.dinosaur_id))
        .where(
            col(UserDinosaur.user_id) == viewer_user_id,
            col(Dinosaur.dinosaur_type_id).in_(type_ids),
        )
        .order_by(col(UserDinosaur.timestamp).desc())
    ).all()
    result: dict[int, str] = {}
    for link, type_id in links:
        tid = int(type_id)
        if tid not in result:
            result[tid] = role_to_status(link.role)
    return result


def viewer_status_for_occurrence(
    session: Session,
    *,
    occurrence_id: int,
    viewer_user_id: int | None,
) -> str | None:
    if viewer_user_id is None:
        return None
    link = session.exec(
        select(UserDinosaur)
        .where(
            col(UserDinosaur.user_id) == viewer_user_id,
            col(UserDinosaur.dinosaur_id) == occurrence_id,
        )
        .order_by(col(UserDinosaur.timestamp).desc())
    ).first()
    if link is None:
        return None
    return role_to_status(link.role)

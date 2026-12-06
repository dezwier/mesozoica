"""Query helpers for dinosaur read APIs."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from sqlalchemy import case, func, or_
from sqlmodel import Session, col, select
from sqlmodel import func as sqlmodel_func

from app.core.exceptions import NotFoundError, ValidationError
from app.features.media.public import DINOSAUR_CURATED_MEDIA_PATH as CURATED_MEDIA_PATH
from app.features.media.public import resolve_dinosaur_card_image_url
from app.features.specimens.application.dinosaurs.size_parse import (
    parse_length_m,
    parse_mass_kg,
    ranges_overlap,
)
from app.models.dinosaur import Dinosaur
from app.models.dinosaur_type import DinosaurType
from app.models.fossil import Fossil
from app.models.user_dinosaur import UserDinosaur, role_to_status
from app.shared.data_sources import DATA_SOURCE_ARCHIVE

SortOption = Literal["name", "random", "fossil_count"]
ListMode = Literal["catalog", "inventory"]
_MAX_SEED_LEN = 64
MESOZOIC_YOUNGER_MA = 66.0
MESOZOIC_OLDER_MA = 252.0

# Catalog name sort: types with curated images first, then alphabetical.
_CATALOG_IMAGE_PRIORITY = case(
    (
        col(DinosaurType.main_image_url).is_not(None)
        & col(DinosaurType.main_image_url).contains(CURATED_MEDIA_PATH),
        0,
    ),
    else_=1,
)


def _archive_fossil_count_subquery():
    return (
        select(
            col(Fossil.dinosaur_id).label("dinosaur_id"),
            func.count(Fossil.id).label("archive_fossil_count"),
        )
        .where(col(Fossil.data_source) == DATA_SOURCE_ARCHIVE)
        .group_by(col(Fossil.dinosaur_id))
        .subquery()
    )


def _archive_fossil_counts_by_type_id(session: Session) -> dict[int, int]:
    rows = session.exec(
        select(col(Fossil.dinosaur_id), func.count(Fossil.id))
        .where(col(Fossil.data_source) == DATA_SOURCE_ARCHIVE)
        .group_by(col(Fossil.dinosaur_id))
    ).all()
    return {int(dino_id): int(count) for dino_id, count in rows if dino_id is not None}


@dataclass(frozen=True)
class DinosaurListRow:
    dinosaur_type: DinosaurType
    occurrence_id: int | None = None
    created_at: datetime | None = None
    image_version: str | None = None


def list_dinosaurs(
    session: Session,
    *,
    limit: int = 200,
    offset: int = 0,
    sort: SortOption = "name",
    seed: str | None = None,
    q: str | None = None,
    ma_younger: float | None = None,
    ma_older: float | None = None,
    has_custom_image: bool = False,
    llm_enriched: bool | None = None,
    diet: list[str] | None = None,
    length_m_min: float | None = None,
    length_m_max: float | None = None,
    mass_kg_min: float | None = None,
    mass_kg_max: float | None = None,
    mode: ListMode = "catalog",
    viewer_user_id: int | None = None,
    taxon_group: str | None = "dinosaur",
) -> tuple[list[DinosaurListRow], int]:
    """Return paginated dinosaur rows for catalog or inventory mode.

    ``taxon_group`` defaults to the dinosaur catalog. ``None`` returns every group.
    """
    if mode == "inventory":
        return _list_inventory_dinosaurs(
            session,
            limit=limit,
            offset=offset,
            sort=sort,
            seed=seed,
            q=q,
            ma_younger=ma_younger,
            ma_older=ma_older,
            has_custom_image=has_custom_image,
            llm_enriched=llm_enriched,
            diet=diet,
            length_m_min=length_m_min,
            length_m_max=length_m_max,
            mass_kg_min=mass_kg_min,
            mass_kg_max=mass_kg_max,
            viewer_user_id=viewer_user_id,
            taxon_group=taxon_group,
        )
    return _list_catalog_dinosaurs(
        session,
        limit=limit,
        offset=offset,
        sort=sort,
        seed=seed,
        q=q,
        ma_younger=ma_younger,
        ma_older=ma_older,
        has_custom_image=has_custom_image,
        llm_enriched=llm_enriched,
        diet=diet,
        length_m_min=length_m_min,
        length_m_max=length_m_max,
        mass_kg_min=mass_kg_min,
        mass_kg_max=mass_kg_max,
        taxon_group=taxon_group,
    )


def _list_catalog_dinosaurs(
    session: Session,
    *,
    limit: int,
    offset: int,
    sort: SortOption,
    seed: str | None,
    q: str | None,
    ma_younger: float | None,
    ma_older: float | None,
    has_custom_image: bool,
    llm_enriched: bool | None,
    diet: list[str] | None,
    length_m_min: float | None,
    length_m_max: float | None,
    mass_kg_min: float | None,
    mass_kg_max: float | None,
    taxon_group: str | None,
) -> tuple[list[DinosaurListRow], int]:
    capped_limit = max(1, min(limit, 500))
    capped_offset = max(0, offset)
    normalized_q, younger, older, time_filter_active = _normalize_filters(
        q=q,
        ma_younger=ma_younger,
        ma_older=ma_older,
    )
    effective_time_filter = time_filter_active and normalized_q is None
    diets = _normalize_diets(diet)
    length_range = _normalize_size_range(length_m_min, length_m_max, label="length_m")
    mass_range = _normalize_size_range(mass_kg_min, mass_kg_max, label="mass_kg")
    size_filter_active = length_range is not None or mass_range is not None

    filtered = _filtered_catalog_select(
        normalized_q=normalized_q,
        ma_younger=younger,
        ma_older=older,
        time_filter_active=effective_time_filter,
        has_custom_image=has_custom_image,
        llm_enriched=llm_enriched,
        diets=diets,
        taxon_group=taxon_group,
    )

    from app.features.media.public import ORIGINAL_VERSION

    if size_filter_active:
        all_rows = list(session.exec(filtered).all())
        all_rows = [
            dino_type
            for dino_type in all_rows
            if _type_matches_size(
                dino_type, length_range=length_range, mass_range=mass_range
            )
        ]
        total = len(all_rows)
        if sort == "random":
            normalized_seed = _require_seed(seed)
            all_rows.sort(
                key=lambda row: hashlib.md5(
                    f"{row.id}{normalized_seed}".encode()
                ).hexdigest()
            )
        elif sort == "fossil_count":
            counts = _archive_fossil_counts_by_type_id(session)
            all_rows.sort(
                key=lambda row: (
                    -counts.get(row.id or 0, 0),
                    row.name or "",
                )
            )
        else:
            all_rows.sort(
                key=lambda row: (
                    0
                    if (row.main_image_url and CURATED_MEDIA_PATH in row.main_image_url)
                    else 1,
                    row.name or "",
                )
            )
        page = all_rows[capped_offset : capped_offset + capped_limit]
        return [
            DinosaurListRow(
                dinosaur_type=dino_type,
                image_version=ORIGINAL_VERSION,
            )
            for dino_type in page
        ], total

    total = session.exec(
        select(sqlmodel_func.count()).select_from(filtered.subquery())
    ).one()

    if sort == "random":
        normalized_seed = _require_seed(seed)
        rows = _list_catalog_random(
            session,
            filtered=filtered,
            seed=normalized_seed,
            offset=capped_offset,
            limit=capped_limit,
        )
    elif sort == "fossil_count":
        count_sq = _archive_fossil_count_subquery()
        rows = list(
            session.exec(
                filtered.outerjoin(
                    count_sq, DinosaurType.id == count_sq.c.dinosaur_id
                )
                .order_by(
                    func.coalesce(count_sq.c.archive_fossil_count, 0).desc(),
                    DinosaurType.name,
                )
                .offset(capped_offset)
                .limit(capped_limit)
            ).all()
        )
    else:
        rows = list(
            session.exec(
                filtered.order_by(_CATALOG_IMAGE_PRIORITY.asc(), DinosaurType.name)
                .offset(capped_offset)
                .limit(capped_limit)
            ).all()
        )

    return [
        DinosaurListRow(
            dinosaur_type=dino_type,
            image_version=ORIGINAL_VERSION,
        )
        for dino_type in rows
    ], int(total)


def _list_inventory_dinosaurs(
    session: Session,
    *,
    limit: int,
    offset: int,
    sort: SortOption,
    seed: str | None,
    q: str | None,
    ma_younger: float | None,
    ma_older: float | None,
    has_custom_image: bool,
    llm_enriched: bool | None,
    diet: list[str] | None,
    length_m_min: float | None,
    length_m_max: float | None,
    mass_kg_min: float | None,
    mass_kg_max: float | None,
    viewer_user_id: int | None,
    taxon_group: str | None,
) -> tuple[list[DinosaurListRow], int]:
    if viewer_user_id is None:
        return [], 0

    capped_limit = max(1, min(limit, 500))
    capped_offset = max(0, offset)
    normalized_q, younger, older, time_filter_active = _normalize_filters(
        q=q,
        ma_younger=ma_younger,
        ma_older=ma_older,
    )
    effective_time_filter = time_filter_active and normalized_q is None
    diets = _normalize_diets(diet)
    length_range = _normalize_size_range(length_m_min, length_m_max, label="length_m")
    mass_range = _normalize_size_range(mass_kg_min, mass_kg_max, label="mass_kg")
    size_filter_active = length_range is not None or mass_range is not None

    linked_dinosaurs = (
        select(col(UserDinosaur.dinosaur_id))
        .where(col(UserDinosaur.user_id) == viewer_user_id)
        .distinct()
    )
    stmt = (
        select(Dinosaur, DinosaurType)
        .join(DinosaurType, col(Dinosaur.dinosaur_type_id) == col(DinosaurType.id))
        .where(col(Dinosaur.id).in_(linked_dinosaurs))
    )
    if taxon_group is not None:
        stmt = stmt.where(col(DinosaurType.taxon_group) == taxon_group)
    if has_custom_image:
        stmt = stmt.where(
            col(DinosaurType.main_image_url).is_not(None),
            col(DinosaurType.main_image_url).contains(CURATED_MEDIA_PATH),
        )
    if llm_enriched is not None:
        stmt = stmt.where(col(DinosaurType.llm_enriched).is_(llm_enriched))
    if diets:
        stmt = stmt.where(func.lower(DinosaurType.diet_type).in_(diets))
    if normalized_q is not None:
        pattern = f"%{normalized_q}%"
        stmt = stmt.where(
            or_(
                col(DinosaurType.name).ilike(pattern),
                col(DinosaurType.wikipedia_title).ilike(pattern),
            )
        )
    if effective_time_filter:
        assert younger is not None and older is not None
        stmt = stmt.where(
            col(DinosaurType.birth).is_not(None),
            col(DinosaurType.death).is_not(None),
            col(DinosaurType.death) <= older,
            col(DinosaurType.birth) >= younger,
        )

    if size_filter_active:
        rows = list(session.exec(stmt).all())
        rows = [
            (occurrence, dino_type)
            for occurrence, dino_type in rows
            if _type_matches_size(
                dino_type, length_range=length_range, mass_range=mass_range
            )
        ]
        total = len(rows)
        if sort == "random":
            normalized_seed = _require_seed(seed)
            rows.sort(
                key=lambda row: hashlib.md5(
                    f"{row[0].id}{row[1].id}{normalized_seed}".encode()
                ).hexdigest()
            )
        else:
            rows.sort(key=lambda row: (row[1].name or "", row[0].id))
        page = rows[capped_offset : capped_offset + capped_limit]
        return [
            DinosaurListRow(
                dinosaur_type=dino_type,
                occurrence_id=int(occurrence.id),
                created_at=occurrence.created_at,
                image_version=occurrence.version,
            )
            for occurrence, dino_type in page
        ], total

    total = session.exec(
        select(sqlmodel_func.count()).select_from(stmt.subquery())
    ).one()

    if sort == "random":
        normalized_seed = _require_seed(seed)
        rows = list(session.exec(stmt).all())
        rows.sort(
            key=lambda row: hashlib.md5(
                f"{row[0].id}{row[1].id}{normalized_seed}".encode()
            ).hexdigest()
        )
        rows = rows[capped_offset : capped_offset + capped_limit]
    else:
        rows = list(
            session.exec(
                stmt.order_by(col(DinosaurType.name), col(Dinosaur.id))
                .offset(capped_offset)
                .limit(capped_limit)
            ).all()
        )

    return [
        DinosaurListRow(
            dinosaur_type=dino_type,
            occurrence_id=int(occurrence.id),
            created_at=occurrence.created_at,
            image_version=occurrence.version,
        )
        for occurrence, dino_type in rows
    ], int(total)


def _normalize_filters(
    *,
    q: str | None,
    ma_younger: float | None,
    ma_older: float | None,
) -> tuple[str | None, float | None, float | None, bool]:
    normalized_q = (q or "").strip() or None

    if ma_younger is None and ma_older is None:
        return normalized_q, None, None, False

    if ma_younger is None or ma_older is None:
        raise ValidationError("ma_younger and ma_older must both be provided")

    younger = max(MESOZOIC_YOUNGER_MA, min(float(ma_younger), MESOZOIC_OLDER_MA))
    older = max(MESOZOIC_YOUNGER_MA, min(float(ma_older), MESOZOIC_OLDER_MA))
    if younger > older:
        raise ValidationError("ma_younger must be less than or equal to ma_older")

    time_filter_active = not (
        younger <= MESOZOIC_YOUNGER_MA and older >= MESOZOIC_OLDER_MA
    )
    return normalized_q, younger, older, time_filter_active


def _normalize_diets(diet: list[str] | None) -> list[str] | None:
    if not diet:
        return None
    cleaned = sorted(
        {
            value.strip().lower()
            for value in diet
            if value and value.strip()
        }
    )
    return cleaned or None


def _normalize_size_range(
    minimum: float | None,
    maximum: float | None,
    *,
    label: str,
) -> tuple[float, float] | None:
    if minimum is None and maximum is None:
        return None
    if minimum is None or maximum is None:
        raise ValidationError(f"{label}_min and {label}_max must both be provided")
    lo = float(minimum)
    hi = float(maximum)
    if lo > hi:
        raise ValidationError(f"{label}_min must be less than or equal to {label}_max")
    return lo, hi


def _type_matches_size(
    dino_type: DinosaurType,
    *,
    length_range: tuple[float, float] | None,
    mass_range: tuple[float, float] | None,
) -> bool:
    if length_range is not None:
        parsed = parse_length_m(dino_type.length)
        if parsed is None:
            return False
        if not ranges_overlap(parsed[0], parsed[1], length_range[0], length_range[1]):
            return False
    if mass_range is not None:
        parsed = parse_mass_kg(dino_type.mass)
        if parsed is None:
            return False
        if not ranges_overlap(parsed[0], parsed[1], mass_range[0], mass_range[1]):
            return False
    return True


def _require_seed(seed: str | None) -> str:
    normalized_seed = (seed or "").strip()
    if not normalized_seed:
        raise ValidationError("seed is required when sort=random")
    return normalized_seed[:_MAX_SEED_LEN]


def _filtered_catalog_select(
    *,
    normalized_q: str | None,
    ma_younger: float | None,
    ma_older: float | None,
    time_filter_active: bool,
    has_custom_image: bool,
    llm_enriched: bool | None,
    diets: list[str] | None,
    taxon_group: str | None = "dinosaur",
):
    stmt = select(DinosaurType)
    if taxon_group is not None:
        stmt = stmt.where(col(DinosaurType.taxon_group) == taxon_group)
    if has_custom_image:
        stmt = stmt.where(
            col(DinosaurType.main_image_url).is_not(None),
            col(DinosaurType.main_image_url).contains(CURATED_MEDIA_PATH),
        )
    if llm_enriched is not None:
        stmt = stmt.where(col(DinosaurType.llm_enriched).is_(llm_enriched))
    if diets:
        stmt = stmt.where(func.lower(DinosaurType.diet_type).in_(diets))
    if normalized_q is not None:
        pattern = f"%{normalized_q}%"
        stmt = stmt.where(
            or_(
                col(DinosaurType.name).ilike(pattern),
                col(DinosaurType.wikipedia_title).ilike(pattern),
            )
        )
    if time_filter_active:
        assert ma_younger is not None and ma_older is not None
        stmt = stmt.where(
            col(DinosaurType.birth).is_not(None),
            col(DinosaurType.death).is_not(None),
            col(DinosaurType.death) <= ma_older,
            col(DinosaurType.birth) >= ma_younger,
        )
    return stmt


def _list_catalog_random(
    session: Session,
    *,
    filtered,
    seed: str,
    offset: int,
    limit: int,
) -> list[DinosaurType]:
    dialect_name = session.get_bind().dialect.name
    if dialect_name == "postgresql":
        order = func.md5(func.concat(DinosaurType.id, seed))
        rows = session.exec(
            filtered.order_by(order).offset(offset).limit(limit)
        ).all()
        return list(rows)

    all_rows = session.exec(filtered).all()
    all_rows.sort(
        key=lambda row: hashlib.md5(f"{row.id}{seed}".encode()).hexdigest()
    )
    return all_rows[offset : offset + limit]


def get_dinosaur_by_id(session: Session, dinosaur_id: int) -> DinosaurType:
    """Fetch a catalog dinosaur type by id (article / detail routes)."""
    row = session.get(DinosaurType, dinosaur_id)
    if row is None:
        raise NotFoundError(f"DinosaurType {dinosaur_id} not found")
    return row


def get_dinosaur_with_revision(
    session: Session, dinosaur_id: int
) -> tuple[DinosaurType, DinosaurType | None]:
    """Fetch catalog type plus article-bearing type for API compat (second may be None)."""
    dino_type = get_dinosaur_by_id(session, dinosaur_id)
    content = dino_type if (dino_type.article or "").strip() else None
    return dino_type, content


def dinosaur_to_summary(
    row: DinosaurListRow,
    *,
    viewer_status: str | None = None,
    owned_occurrences: list | None = None,
    image_run_dates: dict[str, datetime] | None = None,
):
    from app.features.media.public import ORIGINAL_VERSION
    from app.features.specimens.application.dinosaurs.collect import (
        dinosaur_image_run_dates,
    )
    from app.schemas.dinosaur import DinosaurSummary, OwnedOccurrenceThumb

    dino_type = row.dinosaur_type
    type_id = int(dino_type.id)
    version_name = row.image_version or ORIGINAL_VERSION
    run_dates = (
        image_run_dates
        if image_run_dates is not None
        else dinosaur_image_run_dates()
    )
    thumbs: list[OwnedOccurrenceThumb] = []
    if owned_occurrences:
        thumbs = list(owned_occurrences)
    return DinosaurSummary(
        id=int(row.occurrence_id or type_id),
        dinosaur_type_id=type_id,
        name=dino_type.name,
        wikipedia_title=dino_type.wikipedia_title,
        taxon_group=dino_type.taxon_group or "dinosaur",
        birth=dino_type.birth,
        death=dino_type.death,
        period=dino_type.period,
        diet_type=dino_type.diet_type,
        length=dino_type.length,
        mass=dino_type.mass,
        location=dino_type.location,
        short_description=dino_type.short_description,
        cladogram=dict(dino_type.cladogram or {}),
        main_image_url=resolve_dinosaur_card_image_url(
            dinosaur_name=dino_type.name,
            version=row.image_version or ORIGINAL_VERSION,
            fallback_url=dino_type.main_image_url,
        ),
        insert_date=dino_type.insert_date,
        article_date=dino_type.article_date,
        created_at=row.created_at,
        version=row.image_version if row.occurrence_id is not None else None,
        image_run_date=_image_run_date_for(run_dates, version_name),
        llm_enriched_at=dino_type.llm_enriched_at,
        status=viewer_status,
        owned_occurrences=thumbs,
    )


def _image_run_date_for(
    run_dates: dict[str, datetime], version_name: str | None
) -> datetime | None:
    """Match a curated version folder to its meta run_date."""
    from app.features.media.public import ORIGINAL_VERSION

    name = (version_name or "").strip() or ORIGINAL_VERSION
    direct = run_dates.get(name)
    if direct is not None:
        return direct
    folded = name.casefold()
    for folder, when in run_dates.items():
        if folder.casefold() == folded:
            return when
    return None


def owned_occurrences_for_types(
    session: Session,
    *,
    type_ids: list[int],
    viewer_user_id: int | None,
    image_run_dates: dict[str, datetime] | None = None,
) -> dict[int, list]:
    """Owned occurrence thumbs keyed by dinosaur type id for the viewer."""
    from app.features.media.public import ORIGINAL_VERSION
    from app.schemas.dinosaur import OwnedOccurrenceThumb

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

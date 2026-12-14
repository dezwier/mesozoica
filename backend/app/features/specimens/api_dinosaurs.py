"""Dinosaur read and collect endpoints. Owned by the specimens feature."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from sqlmodel import Session

from app.core.database import get_session
from app.core.exceptions import ValidationError
from app.core.security import (
    get_current_admin_user,
    get_current_user,
    get_optional_current_user,
)
from app.features.accounts.public import User
from app.features.ingestion.public import (
    prepare_article_for_display,
    resolve_catalog_group_query,
)
from app.features.media.public import ORIGINAL_VERSION
from app.features.specimens.application.dinosaurs import list_dinosaurs
from app.features.specimens.application.dinosaurs.collect import (
    collect_dinosaur_for_user,
    list_dinosaur_image_versions,
)
from app.features.specimens.application.dinosaurs.discard import discard_dinosaur_for_user
from app.features.specimens.application.dinosaurs.list import (
    DinosaurListRow,
    ListMode,
    dinosaur_to_summary,
    get_dinosaur_with_revision,
)
from app.features.specimens.application.dinosaurs.viewer import (
    owned_occurrences_for_types,
    viewer_status_for_occurrence,
    viewer_statuses_for_types,
)
from app.features.specimens.models.user_dinosaur import DINOSAUR_STATUS_HIDDEN
from app.features.specimens.schemas.dinosaur import (
    CollectDinosaurRequest,
    DinosaurArticleResponse,
    DinosaurImageVersionItem,
    DinosaurImageVersionListResponse,
    DinosaurListResponse,
    DinosaurSummary,
)

router = APIRouter(prefix="/dinosaurs", tags=["dinosaurs"])


@router.get("", response_model=DinosaurListResponse)
def get_dinosaurs(
    session: Session = Depends(get_session),
    current_user: User | None = Depends(get_optional_current_user),
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    sort: str = Query(default="name"),
    seed: str | None = Query(default=None),
    q: str | None = Query(default=None),
    ma_younger: float | None = Query(default=None),
    ma_older: float | None = Query(default=None),
    has_custom_image: bool = Query(default=False),
    llm_enriched: bool | None = Query(default=None),
    diet: list[str] | None = Query(default=None),
    length_m_min: float | None = Query(default=None),
    length_m_max: float | None = Query(default=None),
    mass_kg_min: float | None = Query(default=None),
    mass_kg_max: float | None = Query(default=None),
    mode: ListMode = Query(default="catalog"),
    group: str | None = Query(default=None),
) -> DinosaurListResponse:
    if sort not in ("name", "random", "fossil_count"):
        raise ValidationError("sort must be one of: name, random, fossil_count")
    if mode not in ("catalog", "inventory"):
        raise ValidationError("mode must be one of: catalog, inventory")
    try:
        taxon_group = resolve_catalog_group_query(group)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    viewer_user_id = current_user.id if current_user is not None else None
    rows, total = list_dinosaurs(
        session,
        limit=limit,
        offset=offset,
        sort=sort,  # type: ignore[arg-type]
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
        mode=mode,
        viewer_user_id=viewer_user_id,
        taxon_group=taxon_group,
    )
    from app.features.specimens.application.dinosaurs.collect import (
        dinosaur_image_run_dates,
    )

    image_run_dates = dinosaur_image_run_dates()
    if mode == "catalog":
        type_ids = [int(row.dinosaur_type.id) for row in rows]
        statuses = viewer_statuses_for_types(
            session, type_ids=type_ids, viewer_user_id=viewer_user_id
        )
        owned = owned_occurrences_for_types(
            session,
            type_ids=type_ids,
            viewer_user_id=viewer_user_id,
            image_run_dates=image_run_dates,
        )
        items = [
            dinosaur_to_summary(
                row,
                viewer_status=statuses.get(
                    int(row.dinosaur_type.id), DINOSAUR_STATUS_HIDDEN
                )
                if viewer_user_id is not None
                else None,
                owned_occurrences=owned.get(int(row.dinosaur_type.id), []),
                image_run_dates=image_run_dates,
            )
            for row in rows
        ]
    else:
        items = [
            dinosaur_to_summary(
                row,
                viewer_status=viewer_status_for_occurrence(
                    session,
                    occurrence_id=int(row.occurrence_id),
                    viewer_user_id=viewer_user_id,
                )
                if row.occurrence_id is not None
                else None,
                image_run_dates=image_run_dates,
            )
            for row in rows
        ]
    return DinosaurListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
        has_next=offset + len(items) < total,
    )


@router.get("/image-versions", response_model=DinosaurImageVersionListResponse)
def get_dinosaur_image_versions(
    current_user: User = Depends(get_current_admin_user),
) -> DinosaurImageVersionListResponse:
    """List curated dinosaur image version folders (admin collect picker)."""
    del current_user
    return DinosaurImageVersionListResponse(
        items=[
            DinosaurImageVersionItem(**item)
            for item in list_dinosaur_image_versions()
        ]
    )


@router.post("/{dinosaur_id}/collect", response_model=DinosaurSummary)
def post_collect_dinosaur(
    dinosaur_id: int,
    body: CollectDinosaurRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_admin_user),
) -> DinosaurSummary:
    """Create a new inventory occurrence for a catalog dinosaur type."""
    return collect_dinosaur_for_user(
        session,
        user_id=int(current_user.id),
        dinosaur_type_id=dinosaur_id,
        status=body.status,
        version=body.version,
    )


@router.post("/{dinosaur_id}/discard", status_code=status.HTTP_204_NO_CONTENT)
def post_discard_dinosaur(
    dinosaur_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Remove the caller's links to a dinosaur inventory occurrence."""
    discard_dinosaur_for_user(
        session,
        dinosaur_id=dinosaur_id,
        user_id=int(current_user.id),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{dinosaur_id}/article", response_model=DinosaurArticleResponse)
def get_dinosaur_article(
    dinosaur_id: int,
    session: Session = Depends(get_session),
) -> DinosaurArticleResponse:
    row, revision = get_dinosaur_with_revision(session, dinosaur_id)
    article = prepare_article_for_display(revision.article if revision else None)
    return DinosaurArticleResponse(
        id=row.id,
        name=row.name,
        wikipedia_title=row.wikipedia_title,
        taxon_group=row.taxon_group or "dinosaur",
        article=article,
        article_date=revision.article_date if revision else None,
    )


@router.get("/{dinosaur_id}", response_model=DinosaurSummary)
def get_dinosaur(
    dinosaur_id: int,
    session: Session = Depends(get_session),
    current_user: User | None = Depends(get_optional_current_user),
) -> DinosaurSummary:
    row, revision = get_dinosaur_with_revision(session, dinosaur_id)
    viewer_user_id = current_user.id if current_user is not None else None
    status = None
    if viewer_user_id is not None:
        statuses = viewer_statuses_for_types(
            session, type_ids=[dinosaur_id], viewer_user_id=viewer_user_id
        )
        status = statuses.get(dinosaur_id, DINOSAUR_STATUS_HIDDEN)
    return dinosaur_to_summary(
        DinosaurListRow(
            dinosaur_type=row,
            image_version=ORIGINAL_VERSION,
        ),
        viewer_status=status,
    )

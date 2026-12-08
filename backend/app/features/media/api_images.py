"""Admin upload/list/delete endpoints for curated card images, one router per image kind."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import Response

from app.features.media.application.curated_images.admin_files import (
    CuratedImageListResponse,
    handle_delete,
    handle_list,
    handle_upload,
    require_sync_secret,
)
from app.features.media.application.image_kinds import ImageKind


def image_admin_router(kind: ImageKind) -> APIRouter:
    """/admin/<slug>-images, guarded by the kind's X-<Word>-Image-Sync-Key header."""
    slug = kind.cards.upload_slug
    noun = kind.noun
    router = APIRouter(prefix=f"/admin/{slug}-images", tags=["admin"])

    def require_kind_secret(
        provided: str | None = Header(default=None, alias=f"x-{slug}-image-sync-key"),
    ) -> None:
        require_sync_secret(
            configured_secret=kind.sync_secret,
            provided_header=provided,
            unavailable_detail=f"{noun.capitalize()} image sync is not configured on this server.",
            invalid_detail=f"Invalid {noun} image sync key.",
        )

    @router.get("", response_model=CuratedImageListResponse, name=f"list_{kind.name}_images")
    def list_images(_: None = Depends(require_kind_secret)) -> CuratedImageListResponse:
        return handle_list(target_dir=kind.images_dir)

    @router.put("/{filepath:path}", name=f"upload_{kind.name}_image")
    async def upload_image(filepath: str, request: Request, _: None = Depends(require_kind_secret)) -> Response:
        return await handle_upload(
            filepath=filepath,
            request=request,
            target_dir=kind.images_dir,
            flat_to_original=kind.flat_to_original,
        )

    @router.delete("/{filepath:path}", name=f"delete_{kind.name}_image")
    def delete_image(filepath: str, _: None = Depends(require_kind_secret)) -> Response:
        return handle_delete(filepath=filepath, target_dir=kind.images_dir)

    return router

"""HTTP adapters owned by curated media: one admin image router per kind (dinosaur, fossil,
site type, tool, in that order)."""

from app.features.media.api_images import image_admin_router
from app.features.media.application.image_kinds import IMAGE_KINDS

routers = tuple(image_admin_router(kind) for kind in IMAGE_KINDS.values())

__all__ = ["routers"]

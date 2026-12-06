"""Transitional facade for the media-owned package."""

from app.features.media.application import site_type_generation as _implementation
from app.features.media.application.site_type_generation import *  # noqa: F403
from app.features.media.application.site_type_generation import __all__


def __getattr__(name: str):
    return getattr(_implementation, name)

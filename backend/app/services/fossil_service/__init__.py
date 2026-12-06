"""Transitional facade for the feature-owned package."""

from app.features.specimens.application import fossils as _implementation
from app.features.specimens.application.fossils import *  # noqa: F403
from app.features.specimens.application.fossils import __all__


def __getattr__(name: str):
    return getattr(_implementation, name)

"""Transitional facade for the feature-owned package."""

from app.features.field import application as _implementation
from app.features.field.application import *  # noqa: F403
from app.features.field.application import __all__


def __getattr__(name: str):
    return getattr(_implementation, name)

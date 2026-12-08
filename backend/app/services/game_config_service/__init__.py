"""Transitional alias for the stored game-config services (still imported by app.core.app_factory)."""

import sys

from app.features.game_config import application as _implementation

sys.modules[__name__] = _implementation

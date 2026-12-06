"""Compatibility alias for the feature-owned scheduled job."""

import sys

from app.features.media.jobs import dinosaur_image_generate as _implementation

sys.modules[__name__] = _implementation

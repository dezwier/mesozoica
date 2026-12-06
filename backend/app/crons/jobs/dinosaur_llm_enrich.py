"""Compatibility alias for the feature-owned scheduled job."""

import sys

from app.features.ingestion.jobs import dinosaur_llm_enrich as _implementation

sys.modules[__name__] = _implementation

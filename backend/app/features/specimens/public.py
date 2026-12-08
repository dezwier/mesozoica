"""Supported cross-feature specimen surface."""

import importlib

# Models and contracts first: a module that imports this one mid-cycle still finds them.
from app.features.specimens.models.dinosaur_type import DinosaurType
from app.features.specimens.models.fossil import Fossil
from app.features.specimens.models.user_dinosaur import (
    UserDinosaur,
)
from app.features.specimens.models.user_fossil import (
    FOSSIL_STATUS_DISCOVERED,
    FOSSIL_STATUS_HIDDEN,
    FOSSIL_STATUS_IN_SITU,
    USER_FOSSIL_ROLE_IN_SITU,
    UserFossil,
    role_to_status,
)
from app.features.specimens.schemas.fossil import FossilSummary

# Application names load on first use: specimens' application imports sites and progression,
# which import the models above from here.
_LAZY = {
    "DinosaurKnowledgeSubject": "app.features.specimens.application.dinosaurs.knowledge",
    "DinosaurWikipediaArticle": "app.features.specimens.application.dinosaurs.knowledge",
    "get_latest_dinosaur_wikipedia_article": "app.features.specimens.application.dinosaurs.knowledge",
    "list_dinosaur_knowledge_subjects": "app.features.specimens.application.dinosaurs.knowledge",
    "fossil_row_to_summary": "app.features.specimens.application.fossils.list",
    "get_fossil_by_id": "app.features.specimens.application.fossils.list",
}


def __getattr__(name: str):
    module = _LAZY.get(name)
    if module is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    return getattr(importlib.import_module(module), name)


__all__ = [name for name in globals() if not name.startswith("_") and name != "importlib"] + list(_LAZY)

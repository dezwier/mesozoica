"""The app's errors are the shared lfd-api ones; ``add_error_handlers`` maps them to statuses."""

from lfd_api.errors import AppError as MesozoicaException  # noqa: F401
from lfd_api.errors import NotFoundError, ValidationError  # noqa: F401


class DiscoveryChanceMissError(ValidationError):
    """In range but the discovery_chance roll failed for this visit."""

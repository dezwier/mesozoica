"""The database (shared lfd-api ``Database``): engine and pool, the session dependency, readiness."""

import logging

from lfd_api.database import Database

from app.core.config import settings

logger = logging.getLogger(__name__)

# A session whose connection died mid-request (client gone, statement timeout) is invalidated, not raised.
database = Database(settings.database_url, pool_recycle=300, pool_timeout=10, safe_close=True)
engine = database.engine
db_url = database.url
get_session = database.get_session
init_db = database.init_db
check_connection = database.check_connection


def run_migrations() -> None:
    """Apply Alembic migrations (Postgres only)."""
    if database.is_sqlite:
        return
    from alembic.config import Config

    from alembic import command

    command.upgrade(Config("alembic.ini"), "head")
    logger.info("Database migrations applied")

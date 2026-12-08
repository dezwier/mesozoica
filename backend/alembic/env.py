"""Alembic environment: the shared lfd-api migrations helper on the app's engine and models."""

from pathlib import Path

from lfd_api.migrations import load_env, run_migrations

# Shell variables win over .env, so `DATABASE_URL=sqlite:///... alembic upgrade head` never
# reaches the database named in .env.
load_env(Path(__file__).resolve().parent.parent / ".env")

from alembic import context  # noqa: E402
from app import model_registry  # noqa: E402,F401  (registers every table for autogenerate)
from app.core.database import engine  # noqa: E402

run_migrations(context, engine)

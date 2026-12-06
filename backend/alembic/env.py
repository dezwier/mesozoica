import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    _env_path = Path(__file__).resolve().parent.parent / ".env"
    if _env_path.exists():
        # Variables already set in the shell win over .env, so
        # `DATABASE_URL=sqlite:///... alembic upgrade head` never reaches the
        # database named in .env.
        load_dotenv(_env_path, override=False)
except Exception:
    pass

if not (os.getenv("SECRET_KEY") or "").strip():
    os.environ["ENVIRONMENT"] = "development"

from sqlmodel import SQLModel

from alembic import context
from app import model_registry  # noqa: F401
from app.core.config import settings
from app.core.database import engine

config = context.config

config.set_main_option("sqlalchemy.url", settings.database_url)

target_metadata = SQLModel.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

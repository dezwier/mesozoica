"""Pytest fixtures for API tests."""

import os
import tempfile

# Postgres when TEST_DATABASE_URL is set (CI, learnfromdata shared/ci); SQLite otherwise.
_POSTGRES_URL = os.environ.get("TEST_DATABASE_URL", "").replace("postgres://", "postgresql://", 1)
os.environ.setdefault("DATABASE_URL", _POSTGRES_URL or "sqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-pytest")
os.environ.setdefault("ENVIRONMENT", "development")
# Default the suite to the bundled YAML control board so tests stay independent
# of what happens to be seeded. The stored-config tests opt into "db" per test.
os.environ.setdefault("GAME_CONFIG_SOURCE", "yaml")
# Postgres sessions in UTC, as in CI: a local server in another time zone shifts stored times.
os.environ.setdefault("PGTZ", "UTC")

import app.core.config as _config  # noqa: E402

if _POSTGRES_URL:
    _config.settings.database_url = _POSTGRES_URL
else:
    _test_db = os.path.join(tempfile.gettempdir(), "mesozoica_test.db")
    if os.path.exists(_test_db):
        try:
            os.remove(_test_db)
        except OSError:
            pass
    _config.settings.database_url = f"sqlite:///{_test_db}"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import Session, SQLModel  # noqa: E402

from app.core.database import engine, init_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_versioned_curated_image_dirs(tmp_path_factory, monkeypatch):
    """Keep API tests from resolving against the developer's real images/ tree."""
    root = tmp_path_factory.mktemp("curated-images")
    site_types = root / "site-types"
    tools = root / "tools"
    site_types.mkdir()
    tools.mkdir()
    monkeypatch.setattr(_config.settings, "site_type_images_dir", str(site_types))
    monkeypatch.setattr(_config.settings, "tool_images_dir", str(tools))
    monkeypatch.setattr(_config.settings, "curated_images_data_root", "")
    monkeypatch.setenv("SITE_TYPE_IMAGES_SOURCE_DIR", str(site_types))
    monkeypatch.setenv("TOOL_IMAGES_SOURCE_DIR", str(tools))


@pytest.fixture(autouse=True)
def _no_local_catalog_overrides(monkeypatch):
    """A developer's .env can rename the dinosaur categories; tests use the YAML registry."""
    monkeypatch.delenv("WIKIPEDIA_DINOSAUR_CATEGORY", raising=False)
    monkeypatch.delenv("WIKIPEDIA_FEATHERED_DINOSAUR_CATEGORY", raising=False)


@pytest.fixture(autouse=True)
def _no_live_weather(monkeypatch):
    """Never call Open-Meteo: live weather changes discovery odds and session boosts
    (tests passed offline and failed in CI). Tests that need weather patch it themselves."""
    import httpx

    from app.features.weather.infrastructure import service as weather_service

    def _offline(*_args, **_kwargs):
        raise httpx.ConnectError("no live weather in tests")

    weather_service.clear_weather_cache()
    monkeypatch.setattr(weather_service, "_fetch_open_meteo", _offline)
    yield
    weather_service.clear_weather_cache()


@pytest.fixture(autouse=True)
def _reset_db_between_tests():
    import app.models.models  # noqa: F401

    SQLModel.metadata.drop_all(engine)
    init_db()
    yield


@pytest.fixture(autouse=True)
def _reset_game_config_cache():
    """Drop the cached snapshot so config never leaks across tests."""
    from app.core.game_config_provider import invalidate_game_config_cache

    invalidate_game_config_cache()
    yield
    invalidate_game_config_cache()


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def session():
    with Session(engine) as db_session:
        yield db_session


def register_user(username: str, email: str, full_name: str | None = "Dr. Rex") -> dict:
    """Create a signed-in user directly (sign-up itself goes through Firebase).

    Returns the same shape as POST /auth/firebase: ``access_token`` and ``user``.
    """
    from app.core.security import create_access_token
    from app.features.accounts.application.users import user_to_response
    from app.features.accounts.models.user import User

    with Session(engine) as db:
        user = User(
            username=username,
            email=email,
            firebase_uid=f"uid-{username}",
            full_name=full_name,
            display_name=full_name or username,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return {
            "access_token": create_access_token({"sub": str(user.id)}),
            "user": user_to_response(user).model_dump(mode="json"),
        }

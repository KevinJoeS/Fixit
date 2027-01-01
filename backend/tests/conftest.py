"""Test setup: a real PostgreSQL database built by the migrations, and one rolled-back transaction per test."""

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session

BACKEND = Path(__file__).resolve().parents[1]
_base = make_url(os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://fixit:fixit@localhost:5433/fixit_test"))
if "test" not in (_base.database or ""):
    raise RuntimeError("TEST_DATABASE_URL must name a database with 'test' in it, because the tests erase it.")
_worker = os.environ.get("PYTEST_XDIST_WORKER")
TEST_URL = _base.set(database=f"{_base.database}_{_worker}") if _worker else _base
_storage = tempfile.TemporaryDirectory(prefix="fixit-tests-", ignore_cleanup_errors=True)

# Set before any app module reads the settings, so a local .env cannot leak into the tests.
os.environ.update(
    ENVIRONMENT="test",
    DATABASE_URL=TEST_URL.render_as_string(hide_password=False),
    STORAGE_DIR=_storage.name,
    VISION_PROVIDER="none",
    CORS_ORIGINS="http://localhost:5173",
    ALLOWED_HOSTS="testserver,localhost",
)

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import Settings  # noqa: E402

# No .env at all: a real Gemini key in it must never be used, or paid for, by a test.
Settings.model_config["env_file"] = None
os.environ.pop("GEMINI_API_KEY", None)

from app.ai.llm import get_language_model  # noqa: E402
from app.database.session import get_db  # noqa: E402
from app.diagnostic_rules.loader import CategoryRules, get_categories  # noqa: E402
from app.main import app  # noqa: E402
from app.services.safety.engine import SafetyEngine, get_safety_engine  # noqa: E402
from app.services.vision.registry import get_vision_provider  # noqa: E402
from tests.support import Api, FakeModel, FakeVision  # noqa: E402


def alembic_config() -> Config:
    config = Config(str(BACKEND / "alembic.ini"))
    config.attributes["configure_logging"] = False
    return config


@pytest.fixture(scope="session")
def engine():
    if _worker:
        admin = create_engine(_base, isolation_level="AUTOCOMMIT")
        with admin.connect() as connection:
            found = connection.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": TEST_URL.database}
            )
            if not found:
                connection.execute(text(f'CREATE DATABASE "{TEST_URL.database}"'))
        admin.dispose()
    engine = create_engine(TEST_URL)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    command.upgrade(alembic_config(), "head")
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def running_app(engine) -> Iterator[TestClient]:
    """Starts the app once, which also stores the rule versions and the empty profile."""
    with TestClient(app) as client:
        yield client


@pytest.fixture
def connection(engine, running_app):
    with engine.connect() as connection:
        outer = connection.begin()
        yield connection
        outer.rollback()


@pytest.fixture
def db(connection) -> Iterator[Session]:
    with Session(connection, join_transaction_mode="create_savepoint", expire_on_commit=False) as session:
        yield session


@pytest.fixture
def client(running_app, connection) -> Iterator[TestClient]:
    def request_session() -> Iterator[Session]:
        # A fresh session for each request, as in production, on the test's own connection.
        with Session(connection, join_transaction_mode="create_savepoint", expire_on_commit=False) as session:
            try:
                yield session
                session.commit()
            except BaseException:
                session.rollback()
                raise

    app.dependency_overrides[get_db] = request_session
    yield running_app
    app.dependency_overrides.clear()


@pytest.fixture
def api(client) -> Api:
    api = Api(client)
    api.call("PUT", "/profile", json={"name": "Asha Rao", "currency": "INR"})
    return api


@pytest.fixture
def vision(client) -> FakeVision:
    fake = FakeVision()
    app.dependency_overrides[get_vision_provider] = lambda: fake
    return fake


@pytest.fixture
def model(client) -> FakeModel:
    fake = FakeModel()
    app.dependency_overrides[get_language_model] = lambda: fake
    return fake


@pytest.fixture
def online_model(client) -> FakeModel:
    fake = FakeModel(online=True)
    app.dependency_overrides[get_language_model] = lambda: fake
    return fake


@pytest.fixture(scope="session")
def laptop() -> CategoryRules:
    return get_categories()["laptop"]


@pytest.fixture(scope="session")
def safety() -> SafetyEngine:
    return get_safety_engine()


@pytest.fixture
def storage() -> Path:
    return Path(_storage.name)

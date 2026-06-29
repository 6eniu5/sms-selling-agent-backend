# Configure the app for tests BEFORE importing it: no table auto-creation
# (the fixture handles that) and never touch the real Postgres engine.
import os

os.environ["AUTO_CREATE_TABLES"] = "false"
os.environ["DATABASE_URL"] = "sqlite://"
# Force the deterministic brain in tests: never make a real OpenAI call, even if
# a developer's .env has a KEY. LLM parsing/fallback is tested with a fake client.
os.environ["KEY"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import Session, SQLModel, create_engine  # noqa: E402
from sqlmodel.pool import StaticPool  # noqa: E402

from app.db import get_session  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(name="session")
def session_fixture():
    """Fast, isolated in-memory SQLite DB per test. No Docker needed, so the
    red-green-refactor loop stays instant during the interview."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture(name="client")
def client_fixture(session: Session):
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()

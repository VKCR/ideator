import os
import socket
from collections.abc import Iterator
from pathlib import Path

import pydantic_ai.models
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from config import BACKEND_DIR
from db.session import new_session
from tests.fakes import models as models

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_: object) -> None:
        raise AssertionError("Tests must not use the network")

    monkeypatch.setattr(pydantic_ai.models, "ALLOW_MODEL_REQUESTS", False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test")
    monkeypatch.delenv("IDEATOR_MAX_PROFILES", raising=False)
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)


@pytest.fixture(autouse=True)
def database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A new database for each test, created by the migrations."""
    path = tmp_path / "test.db"
    monkeypatch.setitem(os.environ, "IDEATOR_DB", str(path))
    command.upgrade(Config(BACKEND_DIR / "alembic.ini"), "head")
    return path


@pytest.fixture
def session() -> Iterator[Session]:
    with new_session() as session:
        yield session


@pytest.fixture
def client() -> Iterator[TestClient]:
    from api.main import app

    with TestClient(app) as client:
        yield client


@pytest.fixture
def fixtures() -> Path:
    return FIXTURES

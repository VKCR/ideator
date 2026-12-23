"""Connections to the SQLite database."""

from functools import cache
from pathlib import Path
from typing import Any

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session

from config import BACKEND_DIR, database_path


def _lower(value: Any) -> Any:
    return value.lower() if isinstance(value, str) else value


@cache
def _engine(path: Path) -> Engine:
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{path}")

    @event.listens_for(engine, "connect")
    def configure(connection: Any, _: Any) -> None:
        cursor = connection.cursor()
        # Wait for the other process to finish writing instead of failing.
        cursor.execute("PRAGMA busy_timeout = 10000")
        cursor.execute("PRAGMA journal_mode = WAL")
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.close()
        # SQLite's own version only knows ASCII, so searching "école" would not find "École".
        connection.create_function("lower", 1, _lower, deterministic=True)

    return engine


def get_engine() -> Engine:
    return _engine(database_path())


def new_session() -> Session:
    return Session(get_engine())


def check_schema() -> None:
    """Refuse to work on a database whose migrations have not all been applied."""
    scripts = ScriptDirectory.from_config(Config(BACKEND_DIR / "alembic.ini"))
    with get_engine().connect() as connection:
        current = MigrationContext.configure(connection).get_current_heads()
    if set(current) != set(scripts.get_heads()):
        raise RuntimeError(f"{database_path()} is not up to date. Run: uv run alembic upgrade head")

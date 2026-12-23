from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from config import BACKEND_DIR
from db.models import (
    Action,
    Assessment,
    Competition,
    Confidence,
    Market,
    RawItem,
    Run,
    Startup,
    Verdict,
    now,
)
from db.session import check_schema, get_engine, new_session


def test_migrations_match_the_models() -> None:
    command.check(Config(BACKEND_DIR / "alembic.ini"))


def test_migrations_can_be_undone() -> None:
    command.downgrade(Config(BACKEND_DIR / "alembic.ini"), "base")
    with pytest.raises(RuntimeError, match="alembic upgrade head"):
        check_schema()


def test_datetimes_come_back_in_utc(session: Session) -> None:
    local = datetime(2026, 1, 1, 1, tzinfo=timezone(timedelta(hours=2)))
    session.add(Run(action=Action.INGEST, params={}, created_at=local))
    session.commit()
    with new_session() as other:
        run = other.get_one(Run, 1)
        assert run.created_at == local
        assert run.created_at.tzinfo is UTC


def test_links_must_exist(session: Session) -> None:
    session.add(
        Assessment(
            idea_id=1,
            run_id=1,
            target_market=Market.EU,
            verdict=Verdict.WEAK,
            confidence=Confidence.LOW,
            competition=Competition.NONE,
            report={},
        )
    )
    with pytest.raises(IntegrityError):
        session.commit()


def test_the_api_can_read_while_the_worker_writes(session: Session, database: Path) -> None:
    session.add(Run(action=Action.INGEST, params={}))
    session.flush()
    with get_engine().connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM runs")) == 0


REBUILD_STARTUPS = """
import sqlalchemy as sa
from alembic import op

revision = "test"
down_revision = {head!r}


def upgrade() -> None:
    with op.batch_alter_table("startups", recreate="always") as batch_op:
        batch_op.add_column(sa.Column("extra", sa.Text()))
    {then}
"""


def migrate(tmp_path: Path, then: str) -> None:
    """Apply a migration that rebuilds a table, on top of the real ones."""
    config = Config(BACKEND_DIR / "alembic.ini")
    [head] = ScriptDirectory.from_config(config).get_heads()
    (tmp_path / "test.py").write_text(REBUILD_STARTUPS.format(head=head, then=then))
    versions = BACKEND_DIR / "db/migrations/versions"
    config.set_main_option("version_locations", f"{versions}:{tmp_path}")
    command.upgrade(config, "head")


@pytest.fixture
def linked_startup(session: Session) -> None:
    item = RawItem(source="yc", url="https://a.test", content="", updated_at=now())
    session.add(Startup(name="Acme", items=[item]))
    session.commit()


def read(query: str) -> object:
    with get_engine().connect() as connection:
        return connection.scalar(text(query))


@pytest.mark.usefixtures("linked_startup")
def test_a_migration_can_rebuild_a_table_with_links(tmp_path: Path) -> None:
    migrate(tmp_path, then="pass")
    assert read("SELECT count(*) FROM startup_items JOIN startups ON extra IS NULL") == 1
    assert read("PRAGMA foreign_keys") == 1


@pytest.mark.usefixtures("linked_startup")
@pytest.mark.parametrize(
    ("then", "error"),
    [
        ("raise ValueError('half way')", "half way"),
        ("op.execute('DELETE FROM startups')", "breaks links"),
    ],
)
def test_a_migration_that_fails_changes_nothing(tmp_path: Path, then: str, error: str) -> None:
    with pytest.raises((ValueError, RuntimeError), match=error):
        migrate(tmp_path, then=then)
    assert read("SELECT count(*) FROM pragma_table_info('startups') WHERE name = 'extra'") == 0
    assert read("SELECT count(*) FROM startup_items JOIN startups") == 1
    assert read("PRAGMA foreign_keys") == 1
    check_schema()

"""Runs the migrations on the database selected by IDEATOR_DB."""

from typing import Any, Literal

from alembic import context

from db.models import Base, UTCDateTime
from db.session import get_engine


def render_item(type_: str, item: Any, _: Any) -> str | Literal[False]:
    # Migrations use plain column types, so that they don't depend on the models.
    if type_ == "type" and isinstance(item, UTCDateTime):
        return "sa.DateTime()"
    return False


with get_engine().connect() as connection:
    # Changing a column rebuilds its table. SQLite refuses to while other rows refer to it, unless
    # foreign keys are off, so they are checked at the end instead.
    connection.exec_driver_sql("PRAGMA foreign_keys = OFF")
    connection.commit()
    try:
        # One transaction for everything, so that a migration that fails changes nothing.
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        context.configure(
            connection=connection,
            target_metadata=Base.metadata,
            render_as_batch=True,
            render_item=render_item,
            transactional_ddl=True,
        )
        with context.begin_transaction():
            context.run_migrations()
        if broken := connection.exec_driver_sql("PRAGMA foreign_key_check").all():
            raise RuntimeError(f"The migration breaks links between tables: {broken[:5]}")
        connection.commit()
    finally:
        connection.rollback()
        # The connection goes back to the pool.
        connection.exec_driver_sql("PRAGMA foreign_keys = ON")
        connection.commit()

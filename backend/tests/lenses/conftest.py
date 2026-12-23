"""Launches lenses through the worker, as the app does."""

from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from actions.mine import Params
from db.models import Action, Idea, RawItem, Run, Startup, now
from worker.runner import execute_next_run


@pytest.fixture
def add(session: Session) -> Callable[..., Startup]:
    def add(name: str, *pages: str, **values: Any) -> Startup:
        startup = Startup(name=name, one_liner=f"{name} sells", **({"updated_at": now()} | values))
        startup.items = [
            RawItem(
                source="yc",
                url=f"https://example.com/{name}/{number}",
                content=content,
                updated_at=now(),
            )
            for number, content in enumerate(pages)
        ]
        session.add(startup)
        session.commit()
        return startup

    return add


@pytest.fixture
def launch(session: Session) -> Callable[..., Run]:
    def launch(lens: str, force: bool = False, **params: Any) -> Run:
        options = Params(lens=lens, params=params, force=force)
        run = Run(action=Action.MINE, params=options.model_dump())
        session.add(run)
        session.commit()
        execute_next_run()
        session.refresh(run)
        return run

    return launch


@pytest.fixture
def saved(session: Session) -> Callable[[Run], list[list[str]]]:
    """The names of the startups behind each idea of a run."""

    def saved(run: Run) -> list[list[str]]:
        ideas = session.scalars(select(Idea).where(Idea.run_id == run.id))
        return sorted(sorted(startup.name for startup in idea.inspirations) for idea in ideas)

    return saved

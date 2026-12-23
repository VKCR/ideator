"""Launches the lens twice through the worker, to check what is paid for again."""

from typing import Any

import pytest
from sqlalchemy.orm import Session

from db.models import Action, Run, RunStatus, Startup, now
from tests.fakes import FakeModels
from tests.samples import IDEA
from worker.runner import execute_next_run


@pytest.fixture
def launch(session: Session):
    def launch(**params: Any) -> Run:
        run = Run(
            action=Action.MINE,
            params={"lens": "geographic_arbitrage", "params": params, "force": False},
        )
        session.add(run)
        session.commit()
        execute_next_run()
        session.refresh(run)
        return run

    return launch


@pytest.fixture(autouse=True)
def startups(session: Session) -> None:
    session.add_all(Startup(name=name, updated_at=now()) for name in ("Acme", "Globex"))
    session.commit()


PARAMS = {"target_market": "france", "startups": [1, 2], "theme": ""}


def test_only_the_missing_ideas_are_written_again(launch, models: FakeModels) -> None:
    models.cost = 0.1
    models.answer = lambda prompt: {} if "Acme" in prompt else IDEA
    assert launch(**PARAMS).status == RunStatus.FAILED

    models.prompts.clear()
    models.answer = lambda prompt: IDEA
    assert launch(**PARAMS).status == RunStatus.SUCCEEDED
    [prompt] = models.prompts
    assert "Acme" in prompt

    assert launch(**PARAMS).status == RunStatus.SKIPPED


def test_a_theme_that_nothing_fits_is_paid_for_once(launch, models: FakeModels) -> None:
    models.answer = lambda prompt: {"numbers": []}
    params = {"target_market": "france", "startups": [], "theme": "law"}
    first = launch(**params)
    assert first.status == RunStatus.SUCCEEDED
    assert first.message == "0 ideas written. No startup fits this theme"
    assert launch(**params).status == RunStatus.SKIPPED
    assert len(models.prompts) == 1

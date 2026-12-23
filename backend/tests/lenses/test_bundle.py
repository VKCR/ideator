from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

import lenses.bundle
from actions.mine import Params as MineParams
from db.models import Action, Idea, RawItem, Run, RunStatus, Startup, now
from tests.fakes import FakeModels
from tests.samples import IDEA
from worker.runner import execute_next_run


@pytest.fixture
def add(session: Session) -> Callable[..., Startup]:
    def add(name: str, *pages: str, **values: Any) -> Startup:
        startup = Startup(name=name, one_liner=f"{name} sells", updated_at=now(), **values)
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
    def launch(direction: str = "unbundle", force: bool = False, **params: Any) -> Run:
        options = MineParams(lens="bundle", params={"direction": direction, **params}, force=force)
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


class Answers:
    """What the model chooses."""

    def __init__(self) -> None:
        self.numbers = [1]
        self.bundles = [[1, 2]]
        self.failing = ""

    def __call__(self, prompt: str) -> dict[str, Any]:
        if "Number of startups to choose" in prompt:
            return {"numbers": self.numbers}
        if "Number of groups to choose" in prompt:
            bundles = [{"customer": "Bakers", "numbers": numbers} for numbers in self.bundles]
            return {"bundles": bundles}
        return {} if self.failing and self.failing in prompt else IDEA


@pytest.fixture(autouse=True)
def answers(models: FakeModels) -> Answers:
    answers = Answers()
    models.cost = 0.01
    models.answer = answers
    return answers


def test_unbundling_reads_the_pages(
    add, launch, saved, models: FakeModels, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(lenses.bundle, "MAX_CHARACTERS", 30)
    add("Acme", "Short", "Invoices and stock control")
    assert saved(launch(theme="shops")) == [["Acme"]]
    choice, writing = models.prompts
    assert "Theme: shops\nNumber of startups to choose: 5\n" in choice
    assert "<pages>\nInvoices and stock control\n\nSh\n</pages>" in writing


def test_rebundling_combines_startups(add, launch, saved, answers, models: FakeModels) -> None:
    for name in ("Acme", "Globex", "Initech", "Umbrella"):
        add(name, "A page")
    # Unknown numbers and startups already combined make a group unusable.
    answers.bundles = [[1, 2], [2, 3], [3, 9], [4, 4], [3, 4]]
    assert saved(launch("rebundle")) == [["Acme", "Globex"], ["Initech", "Umbrella"]]
    writing = models.prompts[1]
    assert "Suggested customer: Bakers" in writing
    assert "<pages>" not in writing


def test_startups_to_unbundle_can_be_chosen(add, launch, saved, models: FakeModels) -> None:
    acme, globex, closed = add("Acme"), add("Globex"), add("Initech", active=False)
    run = launch(startups=[acme.id, globex.id, closed.id])
    assert saved(run) == [["Acme"], ["Globex"]]
    assert run.message == "2 ideas written. Left out: Initech (closed)"
    # There is nothing to choose, so no call is spent on it.
    assert len(models.prompts) == 2


def test_startups_to_combine_can_be_chosen(add, launch, saved, models: FakeModels) -> None:
    acme, globex, initech = add("Acme"), add("Globex"), add("Initech")
    assert saved(launch("rebundle", startups=[acme.id, globex.id])) == [["Acme", "Globex"]]
    assert len(models.prompts) == 1
    assert launch("rebundle", startups=[acme.id, globex.id]).status == RunStatus.SKIPPED
    # Another combination of the same startups is something else.
    assert len(saved(launch("rebundle", startups=[acme.id, initech.id]))) == 1

    run = launch("rebundle", startups=[acme.id])
    assert run.status == RunStatus.FAILED
    assert run.error == "It takes at least two startups to combine"


def test_a_startup_is_used_once_in_each_direction(
    session: Session, add, launch, saved, models: FakeModels
) -> None:
    acme = add("Acme")
    assert saved(launch()) == [["Acme"]]
    assert launch().status == RunStatus.SKIPPED
    skipped = launch(count=1)
    assert skipped.message == (
        "These startups have already inspired ideas for this market and direction (unbundle)"
    )
    add("Globex")
    assert saved(launch("rebundle")) == [["Acme", "Globex"]]
    assert saved(launch(count=1)) == [["Globex"]]
    assert saved(launch(target_market="world")) == [["Acme"]]

    models.prompts.clear()
    assert launch(force=True).status == RunStatus.SUCCEEDED
    assert "clearly different" in models.prompts[-1]

    acme.updated_at = now() + timedelta(seconds=1)
    session.commit()
    assert saved(launch(count=2)) == [["Acme"]]


@pytest.mark.parametrize("direction", ["unbundle", "rebundle"])
def test_a_failed_run_only_gives_the_missing_ideas(
    add, launch, saved, answers, models: FakeModels, direction: str
) -> None:
    for name in ("Acme", "Globex", "Initech", "Umbrella"):
        add(name)
    answers.numbers = [1, 3]
    answers.bundles = [[1, 2], [3, 4]]
    answers.failing = "Initech"
    first = launch(direction, count=2)
    assert (first.status, len(saved(first))) == (RunStatus.FAILED, 1)

    # Forcing asks for every idea again.
    models.prompts.clear()
    launch(direction, count=2, force=True)
    assert "to choose: 2\n" in models.prompts[0]
    # By now, there are as many ideas as were asked for.
    models.prompts.clear()
    assert launch(direction, count=2).status == RunStatus.SKIPPED
    assert models.prompts == []


def test_a_relaunch_asks_for_the_missing_number(add, launch, answers, models: FakeModels) -> None:
    add("Acme")
    add("Globex")
    answers.numbers = [1, 2]
    answers.failing = "Globex"
    assert launch(count=2).status == RunStatus.FAILED
    models.prompts.clear()
    answers.numbers, answers.failing = [1], ""
    assert launch(count=2).status == RunStatus.SUCCEEDED
    assert "Number of startups to choose: 1\n" in models.prompts[0]
    assert "Acme" not in models.prompts[0]


def test_nothing_fits(add, launch, answers) -> None:
    add("Acme")
    answers.numbers, answers.bundles = [], []
    assert launch(theme="law").message == "0 ideas written. No startup fits this theme"
    assert launch("rebundle").message == "0 ideas written. No startup fits this market"


@pytest.mark.parametrize("direction", ["unbundle", "rebundle"])
def test_a_choice_outside_the_list_is_an_error(add, launch, answers, direction: str) -> None:
    add("Acme")
    answers.numbers, answers.bundles = [9], [[8, 9]]
    run = launch(direction)
    assert run.status == RunStatus.FAILED
    assert "Could not choose the startups" in run.error

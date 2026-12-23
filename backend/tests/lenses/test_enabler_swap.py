from collections.abc import Callable
from typing import Any

import numpy as np
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

import lenses.enabler_swap
from actions.mine import Params as MineParams
from config import get_config
from db.models import Action, Idea, Run, RunStatus, Startup, now
from llm import LLM, CallError
from tests.fakes import FakeModels
from tests.samples import IDEA
from worker.runner import execute_next_run


@pytest.fixture
def add(session: Session) -> Callable[..., Startup]:
    def add(name: str, *vector: float, **values: Any) -> Startup:
        startup = Startup(
            name=name,
            one_liner=f"{name} sells",
            updated_at=now(),
            embedding=np.asarray(vector or (1, 0), dtype=np.float32).tobytes(),
            embedding_model=get_config().embeddings.model,
            **values,
        )
        session.add(startup)
        session.commit()
        return startup

    return add


@pytest.fixture
def launch(session: Session) -> Callable[..., Run]:
    def launch(force: bool = False, **params: Any) -> Run:
        options = MineParams(lens="enabler_swap", params=params, force=force)
        run = Run(action=Action.MINE, params=options.model_dump())
        session.add(run)
        session.commit()
        execute_next_run()
        session.refresh(run)
        return run

    return launch


@pytest.fixture
def saved(session: Session) -> Callable[[Run], list[Idea]]:
    def saved(run: Run) -> list[Idea]:
        return list(session.scalars(select(Idea).where(Idea.run_id == run.id).order_by(Idea.id)))

    return saved


class Answers:
    """What the model answers at each step."""

    def __init__(self) -> None:
        # The pages that prove each enabler.
        self.enablers = [[1, 2]]
        # The enabler and the startup of each pair.
        self.matches = [(1, 1)]
        self.failing = ""

    def __call__(self, prompt: str) -> dict[str, Any]:
        if "<notes>" in prompt:
            return {
                "enablers": [
                    {
                        "name": f"Law {n}",
                        "description": f"Law {n} forces shops",
                        "need": "Software",
                        "pages": pages,
                    }
                    for n, pages in enumerate(self.enablers, 1)
                ]
            }
        if "<enablers>" in prompt:
            return {
                "matches": [
                    {"enabler": enabler, "startup": startup, "link": "It is now required"}
                    for enabler, startup in self.matches
                ]
            }
        return {} if self.failing and self.failing in prompt else IDEA


@pytest.fixture(autouse=True)
def answers(models: FakeModels, monkeypatch: pytest.MonkeyPatch) -> Answers:
    answers = Answers()
    models.cost = 0.01
    models.answer = answers
    models.notes = "Three laws"
    models.pages = [
        {"url": f"https://gov.example/{n}", "title": f"Page {n}", "content": f"Article {n}"}
        for n in (1, 2, 3)
    ]

    async def embed(self: LLM, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0] for _ in texts]

    monkeypatch.setattr(LLM, "embed", embed)
    return answers


def test_an_idea_keeps_the_pages_that_prove_its_enabler(
    add, launch, saved, answers, models: FakeModels
) -> None:
    acme, globex = add("Acme"), add("Globex")
    answers.enablers = [[1], [3, 2, 3], [1]]
    # Unknown numbers and enablers already used are ignored.
    answers.matches = [(2, 2), (2, 1), (9, 1), (1, 9), (1, 1)]
    run = launch(theme="shops", count=3)
    assert (run.status, run.message) == (RunStatus.SUCCEEDED, "2 ideas written")
    ideas = {idea.inspirations[0].name: idea for idea in saved(run)}
    assert set(ideas) == {acme.name, globex.name}
    assert ideas["Globex"].sources == [
        {"number": 1, "title": "Page 2", "url": "https://gov.example/2"},
        {"number": 2, "title": "Page 3", "url": "https://gov.example/3"},
    ]

    research, listing, _, *writing = models.prompts
    assert "Theme: shops" in research
    assert f"Today: {now():%d %B %Y}" in research
    assert "Number of enablers to list: 6 at most" in listing
    [prompt] = [prompt for prompt in writing if "Law 2" in prompt]
    # Only the pages about this enabler are given.
    assert "Article 2" in prompt and "Article 3" in prompt and "Article 1" not in prompt


def test_a_made_up_page_is_refused(add, launch, answers, models: FakeModels) -> None:
    add("Acme")
    answers.enablers = [[4]]
    run = launch()
    assert run.status == RunStatus.FAILED
    assert "Could not look for enablers" in run.error


def test_only_startups_absent_from_the_market_are_used(add, launch, models: FakeModels) -> None:
    acme = add("Acme")
    french = add("Initech", hq_country="FR")
    run = launch(startups=[acme.id, french.id])
    assert run.message == "1 idea written. Left out: Initech (already in France)"
    # The research is about the startups that the user chose.
    assert "Acme sells" in models.prompts[0]
    assert all("Initech" not in prompt for prompt in models.prompts)


def test_only_the_closest_startups_are_compared(
    add, launch, models: FakeModels, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(lenses.enabler_swap, "CANDIDATES", 2)
    add("Far", 0, 1)
    add("Near", 1, 0.1)
    add("Close", 1, 0)
    launch()
    assert "Far" not in models.prompts[2]
    assert "Near" in models.prompts[2] and "Close" in models.prompts[2]

    async def fail(self: LLM, texts: list[str]) -> None:
        raise CallError("Down")

    # Then those with the most traction are.
    monkeypatch.setattr(LLM, "embed", fail)
    models.prompts.clear()
    assert launch(count=1).status == RunStatus.SUCCEEDED
    assert "Far" in models.prompts[2]


def test_the_startups_closest_to_each_enabler_are_compared(
    add, launch, answers, models: FakeModels, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(lenses.enabler_swap, "CANDIDATES", 1)
    add("First", 1, 0)
    add("Second", 0, 1)
    add("Between", 1, 1)
    answers.enablers = [[1], [2]]

    async def embed(self: LLM, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0] if "Law 1" in text else [0.0, 1.0] for text in texts]

    monkeypatch.setattr(LLM, "embed", embed)
    launch()
    assert "First" in models.prompts[2] and "Second" in models.prompts[2]
    assert "Between" not in models.prompts[2]


def test_a_second_run_looks_for_other_enablers(add, launch, models: FakeModels) -> None:
    add("Acme")
    launch()
    assert launch().status == RunStatus.SKIPPED
    models.prompts.clear()
    assert launch(force=True).status == RunStatus.SUCCEEDED
    research, listing, _, writing = models.prompts
    for prompt in (research, listing):
        assert f"- {IDEA['title']}: {IDEA['enabler']}" in prompt
    assert "clearly different" in writing


def test_a_failed_run_only_gives_the_missing_ideas(
    add, launch, saved, answers, models: FakeModels
) -> None:
    add("Acme")
    add("Globex")
    answers.enablers = [[1], [2]]
    answers.matches = [(1, 1), (2, 2)]
    answers.failing = "Enabler: Law 2"
    first = launch(count=2)
    assert (first.status, len(saved(first))) == (RunStatus.FAILED, 1)

    models.prompts.clear()
    answers.failing = ""
    second = launch(count=2)
    assert (second.status, len(saved(second))) == (RunStatus.SUCCEEDED, 1)
    assert "Number of pairs to choose: 1\n" in models.prompts[2]
    assert launch(count=2).status == RunStatus.SKIPPED


def test_forcing_a_failed_run_asks_for_every_idea(add, launch, answers, models: FakeModels) -> None:
    add("Acme")
    answers.enablers = [[1], [2]]
    answers.matches = [(1, 1), (2, 1)]
    answers.failing = "Enabler: Law 2"
    assert launch(count=2).status == RunStatus.FAILED
    models.prompts.clear()
    launch(count=2, force=True)
    assert "Number of pairs to choose: 2\n" in models.prompts[2]


@pytest.mark.parametrize(
    ("enablers", "theme", "message"),
    [
        ([], "", "0 ideas written. No enabler was found"),
        ([], "law", "0 ideas written. No enabler fits this theme"),
        ([[1]], "", "0 ideas written. No startup fits the enablers found"),
    ],
)
def test_nothing_fits(
    add, launch, answers, enablers: list[list[int]], theme: str, message: str
) -> None:
    add("Acme")
    answers.enablers, answers.matches = enablers, []
    run = launch(theme=theme)
    assert (run.status, run.message) == (RunStatus.SUCCEEDED, message)


def test_a_research_without_pages_fails(add, launch, models: FakeModels) -> None:
    add("Acme")
    models.pages = []
    run = launch()
    assert run.status == RunStatus.FAILED
    assert "found no page" in run.error


def test_a_choice_outside_the_list_is_an_error(add, launch, answers) -> None:
    add("Acme")
    answers.matches = [(7, 7)]
    run = launch()
    assert run.status == RunStatus.FAILED
    assert "chose none from the list" in run.error

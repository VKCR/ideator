from collections.abc import Callable
from datetime import timedelta
from typing import Any

import numpy as np
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

import lenses.common
from actions.mine import Params as MineParams
from config import get_config
from db.models import Action, Idea, Run, RunStatus, Startup, now
from lenses.trend_cluster import find_groups
from llm import LLM, CallError
from tests.fakes import FakeModels
from tests.samples import IDEA
from worker.runner import execute_next_run


def embedding(*vector: float) -> dict[str, Any]:
    return {
        "embedding": np.asarray(vector, dtype=np.float32).tobytes(),
        "embedding_model": get_config().embeddings.model,
    }


@pytest.fixture
def add(session: Session) -> Callable[..., list[Startup]]:
    """Adds similar startups, along one axis out of three."""

    def add(prefix: str, count: int, axis: int, spread: float = 0.1) -> list[Startup]:
        vectors = np.zeros((count, 3 + count))
        vectors[:, axis] = 1
        vectors[np.arange(count), 3 + np.arange(count)] = spread
        startups = [
            Startup(
                name=f"{prefix}{number}",
                one_liner=f"{prefix} sells",
                updated_at=now(),
                # Every vector needs the same length.
                **embedding(*vector, *[0.0] * (17 - count)),
            )
            for number, vector in enumerate(vectors, 1)
        ]
        session.add_all(startups)
        session.commit()
        return startups

    return add


@pytest.fixture
def launch(session: Session) -> Callable[..., Run]:
    def launch(force: bool = False, **params: Any) -> Run:
        options = MineParams(lens="trend_cluster", params=params, force=force)
        run = Run(action=Action.MINE, params=options.model_dump())
        session.add(run)
        session.commit()
        execute_next_run()
        session.refresh(run)
        return run

    return launch


@pytest.fixture(autouse=True)
def trends(models: FakeModels) -> list[list[int]]:
    """The numbers of the startups in each trend that the model chooses."""
    trends = [[1, 2, 3, 4]]
    models.cost = 0.01
    models.answer = lambda prompt: (
        {
            "trends": [
                {"name": f"Trend {n}", "shared": "They sell", "numbers": numbers}
                for n, numbers in enumerate(trends, 1)
            ]
        }
        if "<group>" in prompt
        else IDEA
    )
    return trends


@pytest.fixture
def saved(session: Session) -> Callable[[Run], list[list[str]]]:
    """The names of the startups behind each idea of a run."""

    def saved(run: Run) -> list[list[str]]:
        ideas = session.scalars(select(Idea).where(Idea.run_id == run.id).order_by(Idea.id))
        return [sorted(startup.name for startup in idea.inspirations) for idea in ideas]

    return saved


def names(startups: list[Startup]) -> list[str]:
    return sorted(startup.name for startup in startups)


def test_similar_startups_are_grouped(add) -> None:
    close, loose, few = add("A", 4, 0), add("B", 5, 1, spread=0.4), add("C", 3, 2)
    unknown = Startup(name="Unknown")
    other = Startup(name="Other", embedding=close[0].embedding, embedding_model="other/model")
    groups = find_groups([*few, *loose, *close, unknown, other])
    # The most similar first, without groups that are too small.
    assert [names(group.startups) for group in groups] == [names(close), names(loose)]


def test_a_group_that_is_too_large_is_split(add) -> None:
    left, right = add("A", 10, 0), add("B", 10, 0, spread=0.3)
    groups = find_groups([*left, *right])
    assert groups
    assert all(4 <= len(group.startups) <= 15 for group in groups)
    grouped = [startup.id for group in groups for startup in group.startups]
    assert len(grouped) == len(set(grouped))


def test_startups_that_are_too_different_are_not_grouped(add) -> None:
    assert find_groups(add("A", 6, 0, spread=2)) == []
    assert find_groups([]) == []


def test_each_trend_gives_an_idea(add, launch, saved, trends, models: FakeModels) -> None:
    add("A", 5, 0)
    add("B", 4, 1, spread=0.2)
    # Unknown numbers, trends that are too small and other trends from the same group are ignored.
    trends[:] = [[1, 2, 3, 99], [6, 7], [3, 4, 5], [6, 7, 8, 9]]
    run = launch()
    assert (run.status, run.message) == (RunStatus.SUCCEEDED, "2 ideas written")
    ideas = saved(run)
    assert sorted(len(startups) for startups in ideas) == [3, 4]
    assert ["B1", "B2", "B3", "B4"] in ideas
    choice, *writing = models.prompts
    assert "Number of trends to choose: 3\n" in choice
    assert choice.count("<group>") == 2
    assert all("Trend: Trend " in prompt and "They sell" in prompt for prompt in writing)


def test_a_group_is_used_once(session: Session, add, launch, saved, trends) -> None:
    first, second = add("A", 5, 0), add("B", 4, 1, spread=0.2)
    trends[:] = [[1, 2, 3]]
    [members] = saved(launch())
    assert launch().status == RunStatus.SKIPPED
    # The first group was used, so only the second one is left.
    trends[:] = [[1, 2, 3, 4]]
    assert saved(launch(count=1)) == [names(second)]
    skipped = launch(count=2)
    assert (skipped.status, skipped.message) == (
        RunStatus.SKIPPED,
        "These trends have already inspired ideas for this market",
    )
    assert launch(target_market="world").status == RunStatus.SUCCEEDED

    used = next(startup for startup in first if startup.name in members)
    used.updated_at = now() + timedelta(seconds=1)
    session.commit()
    trends[:] = [[1, 2, 3]]
    assert len(saved(launch(count=2))) == 1


def test_forcing_gives_the_earlier_ideas(add, launch, models: FakeModels) -> None:
    add("A", 4, 0)
    launch()
    models.prompts.clear()
    assert launch(force=True).status == RunStatus.SUCCEEDED
    assert "clearly different" in models.prompts[-1]
    # The idea comes from four startups, but is only given once.
    assert models.prompts[-1].count(IDEA["pitch"]) == 1


def test_a_failed_run_only_gives_the_missing_ideas(
    add, launch, saved, trends, models: FakeModels
) -> None:
    add("A", 4, 0)
    add("B", 4, 1, spread=0.2)
    trends[:] = [[1, 2, 3, 4], [5, 6, 7, 8]]
    answer = models.answer
    models.answer = lambda prompt: {} if "Trend: Trend 2" in prompt else answer(prompt)
    first = launch(count=2)
    assert (first.status, saved(first)) == (RunStatus.FAILED, [["A1", "A2", "A3", "A4"]])

    models.prompts.clear()
    models.answer = answer
    trends[:] = [[1, 2, 3, 4]]
    second = launch(count=2)
    assert (second.status, saved(second)) == (RunStatus.SUCCEEDED, [["B1", "B2", "B3", "B4"]])
    assert "Number of trends to choose: 1\n" in models.prompts[0]


def test_chosen_startups_form_one_trend(add, launch, saved, models: FakeModels) -> None:
    startups = [*add("A", 1, 0), *add("B", 1, 1), *add("C", 1, 2)]
    run = launch(startups=[startup.id for startup in startups])
    assert saved(run) == [["A1", "B1", "C1"]]
    # They are not compared to others, so there is a single call.
    assert len(models.prompts) == 1
    assert launch(startups=[startup.id for startup in startups]).status == RunStatus.SKIPPED


def test_a_trend_needs_two_startups(session: Session, add, launch, models: FakeModels) -> None:
    startups = add("A", 2, 0)
    startups[1].active = False
    session.commit()
    run = launch(startups=[startup.id for startup in startups])
    assert run.status == RunStatus.FAILED
    assert "at least two startups. Left out: A2 (closed)" in run.error
    assert models.prompts == []


def test_too_few_similar_startups(add, launch, models: FakeModels) -> None:
    add("A", 3, 0)
    run = launch()
    assert run.status == RunStatus.SUCCEEDED
    assert run.message == ("0 ideas written. There are not enough similar startups to form a group")
    assert models.prompts == []


def test_the_groups_closest_to_the_theme_come_first(
    add, launch, trends, models: FakeModels, monkeypatch: pytest.MonkeyPatch
) -> None:
    add("A", 4, 0)
    add("B", 4, 1, spread=0.2)

    async def embed(self: LLM, texts: list[str]) -> list[list[float]]:
        return [[0.0, 1.0] + [0.0] * 18 for _ in texts]

    monkeypatch.setattr(LLM, "embed", embed)
    trends.clear()
    run = launch(theme="law")
    assert run.message == "0 ideas written. No trend fits this theme"
    assert "Theme: law\n" in models.prompts[0]
    assert models.prompts[0].index("B1") < models.prompts[0].index("A1")

    async def fail(self: LLM, texts: list[str]) -> None:
        raise CallError("Down")

    monkeypatch.setattr(LLM, "embed", fail)
    launch(theme="health")
    assert models.prompts[1].index("A1") < models.prompts[1].index("B1")


def test_a_choice_outside_the_list_is_an_error(add, launch, trends) -> None:
    add("A", 4, 0)
    trends[:] = [[77, 78, 79]]
    run = launch()
    assert run.status == RunStatus.FAILED
    assert "no trend had enough startups from one group" in run.error


def test_a_trend_from_a_small_part_of_a_group_is_not_repeated(
    add, launch, saved, trends, models: FakeModels
) -> None:
    add("A", 7, 0)
    add("B", 4, 1, spread=0.2)
    trends[:] = [[1, 2, 3], [8, 9, 10, 11]]
    answer = models.answer
    models.answer = lambda prompt: {} if "Trend: Trend 2" in prompt else answer(prompt)
    assert launch(count=2).status == RunStatus.FAILED

    models.answer = answer
    trends[:] = [[1, 2, 3, 4]]
    assert saved(launch(count=2)) == [["B1", "B2", "B3", "B4"]]


def test_the_ideas_of_failed_runs_count_until_their_startups_change(
    session: Session, add, launch, trends, models: FakeModels
) -> None:
    startups = [*add("A", 4, 0), *add("B", 4, 1, spread=0.2)]
    trends[:] = [[1, 2, 3, 4], [5, 6, 7, 8]]
    answer = models.answer
    models.answer = lambda prompt: {} if "Trend: Trend 2" in prompt else answer(prompt)
    assert launch(count=2).status == RunStatus.FAILED
    # The same trend again, which only counts once.
    assert launch(count=2, force=True).status == RunStatus.FAILED
    models.prompts.clear()
    trends[:] = [[5, 6, 7, 8], [1, 2, 3, 4]]
    launch(count=2)
    assert "Number of trends to choose: 1\n" in models.prompts[0]

    for startup in startups:
        startup.updated_at = now() + timedelta(seconds=1)
    session.commit()
    models.prompts.clear()
    launch(count=2)
    assert "Number of trends to choose: 2\n" in models.prompts[0]


def test_a_group_that_is_mostly_new_can_be_used_again(add, launch, trends) -> None:
    add("A", 4, 0)
    trends[:] = [[1, 2, 3, 4]]
    launch()
    add("A", 4, 0)
    assert launch().status == RunStatus.SKIPPED
    add("A", 1, 0)
    assert launch().status == RunStatus.SUCCEEDED


def test_a_trend_comes_from_one_group(add, launch, saved, trends) -> None:
    add("A", 4, 0)
    add("B", 4, 1, spread=0.2)
    trends[:] = [[1, 2, 5, 6], [5, 6, 7, 1]]
    [members] = saved(launch())
    assert len(members) == 3
    assert all(name.startswith("B") for name in members)


def test_startups_that_can_not_be_compared_yet(
    session: Session, add, launch, models: FakeModels
) -> None:
    startups = add("A", 5, 0)
    for startup in startups:
        startup.embedding_model = "other/model"
    session.commit()
    run = launch()
    assert run.status == RunStatus.FAILED
    assert "Launch an ingestion first" in run.error
    assert models.prompts == []

    # Even one is enough to miss a trend, and a success would make the lens skip the next run.
    for startup in startups[:4]:
        startup.embedding_model = get_config().embeddings.model
    session.commit()
    assert launch().status == RunStatus.FAILED
    startups[4].embedding_model = get_config().embeddings.model
    session.commit()
    assert launch().status == RunStatus.SUCCEEDED


def test_an_idea_counts_once_when_its_group_was_split(
    session: Session, add, launch, trends, models: FakeModels
) -> None:
    first = add("A", 6, 0)
    add("B", 4, 1, spread=0.2)
    trends[:] = [[1, 2, 3, 4, 5, 6], [7, 8, 9, 10]]
    answer = models.answer
    models.answer = lambda prompt: {} if "Trend: Trend 2" in prompt else answer(prompt)
    assert launch(count=2).status == RunStatus.FAILED

    # Half of them move to another subject, each half with a new startup.
    for startup in first[3:]:
        startup.embedding = embedding(*[0] * 2, 1, *[0] * 17)["embedding"]
    session.commit()
    add("A", 1, 0)
    add("C", 1, 2)
    models.prompts.clear()
    launch(count=2)
    assert "Number of trends to choose: 1\n" in models.prompts[0]


def test_the_number_of_startups_compared_is_limited(
    add, launch, trends, models: FakeModels, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(lenses.common, "MAX_CANDIDATES", 10)
    add("A", 5, 0)
    add("B", 4, 1, spread=0.2)
    add("C", 4, 2, spread=0.3)
    launch()
    assert models.prompts[0].count("<group>") == 2
    assert "C1" not in models.prompts[0]

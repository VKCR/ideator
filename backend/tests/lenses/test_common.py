import asyncio

import numpy as np
import pytest
from sqlalchemy.orm import Session

import lenses.common
from actions.base import RunContext
from config import get_config
from db.models import Action, FundingStage, Run, Startup
from lenses import LENSES
from lenses.common import shortlist
from llm import LLM, CallError


@pytest.fixture
def context(session: Session) -> RunContext:
    run = Run(action=Action.MINE, params={})
    session.add(run)
    session.commit()
    return RunContext(session, run)


@pytest.fixture
def startups(monkeypatch: pytest.MonkeyPatch) -> list[Startup]:
    """More startups than can be compared, from the closest to the theme to the furthest."""
    monkeypatch.setattr(lenses.common, "MAX_CANDIDATES", 2)
    monkeypatch.setattr(lenses.common, "MAX_MATCHES", 2)

    async def embed(self: LLM, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0] for _ in texts]

    monkeypatch.setattr(LLM, "embed", embed)
    model = get_config().embeddings.model

    def make(name: str, *vector: float, **values: object) -> Startup:
        embedding = np.asarray(vector, dtype=np.float32).tobytes() if vector else None
        values = {"funding_stage": FundingStage.UNKNOWN} | values
        return Startup(name=name, embedding=embedding, embedding_model=model, **values)

    return [
        make("Close", 5, 1),
        make("Near", 1, 1, funding_stage=FundingStage.SEED),
        make("Far", -1, 0, funding_stage=FundingStage.SERIES_A, total_raised=10),
        make("Unknown", funding_stage=FundingStage.SERIES_A, total_raised=5),
    ]


def names(startups: list[Startup]) -> list[str]:
    return [startup.name for startup in startups]


def test_the_closest_to_the_theme_are_compared(context: RunContext, startups) -> None:
    # Then in order of traction.
    assert names(asyncio.run(shortlist(context, startups, "law"))) == ["Near", "Close"]


def test_without_a_theme_traction_decides(context: RunContext, startups) -> None:
    assert names(asyncio.run(shortlist(context, startups))) == ["Far", "Unknown"]


def test_a_theme_that_can_not_be_compared_is_left_to_the_model(
    context: RunContext, startups, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fail(self: LLM, texts: list[str]) -> None:
        raise CallError("Down")

    monkeypatch.setattr(LLM, "embed", fail)
    assert names(asyncio.run(shortlist(context, startups, "law"))) == ["Far", "Unknown"]


def test_an_embedding_from_another_model_is_not_compared(context: RunContext, startups) -> None:
    startups[0].embedding_model = "other/model"
    assert names(asyncio.run(shortlist(context, startups, "law"))) == ["Far", "Near"]


def test_the_best_described_come_first_when_nothing_is_known(context: RunContext) -> None:
    startups = [Startup(name="Vague"), Startup(name="Clear", problem="Anvils are rare")]
    assert names(asyncio.run(shortlist(context, startups))) == ["Clear", "Vague"]


@pytest.mark.parametrize("name", LENSES)
def test_the_form_can_read_the_parameters(name: str) -> None:
    schema = LENSES[name].Params.model_json_schema()
    assert "$ref" not in str(schema)
    assert all("title" in field for field in schema["properties"].values())

import asyncio
from datetime import UTC, date, datetime, timedelta

import numpy as np
import pytest
from pydantic import ValidationError
from pydantic_ai.embeddings import TestEmbeddingModel
from sqlalchemy.orm import Session

from actions.base import RunContext
from actions.profiles import Profile, compute_embeddings, write_profiles
from config import get_config
from db.models import Action, FundingStage, RawItem, Run, Startup, now
from errors import RunError
from tests.fakes import FakeModels
from tests.samples import PROFILE


@pytest.fixture
def context(session: Session) -> RunContext:
    run = Run(action=Action.INGEST, params={})
    session.add(run)
    session.commit()
    return RunContext(session, run)


def add_startup(session: Session, name: str, *contents: str) -> Startup:
    items = [
        RawItem(
            source="dir",
            url=f"https://dir.test/{name}/{index}",
            content=content,
            published_at=datetime(2026, 1, 1 + index, tzinfo=UTC),
            updated_at=now(),
        )
        for index, content in enumerate(contents or ["About us"])
    ]
    startup = Startup(name=name, items=items)
    session.add(startup)
    session.commit()
    return startup


def write(context: RunContext) -> str:
    return str(asyncio.run(write_profiles(context, 0, 1)))


def test_a_profile_is_written_from_every_item(
    session: Session, context: RunContext, models: FakeModels
) -> None:
    models.answer = lambda prompt: PROFILE
    acme = add_startup(session, "Acme", "Older news", "Latest news")
    assert write(context) == "1 profile written"

    [prompt] = models.prompts
    assert prompt.index("Latest news") < prompt.index("Older news")
    assert (acme.one_liner, acme.vertical) == ("Sells anvils online", "retail_ecommerce")
    assert (acme.funding_stage, acme.last_funded_at) == (FundingStage.SEED, date(2026, 5, 1))
    assert acme.total_raised == round(1_000_000 * get_config().euro_rates["USD"])
    assert context.run.llm_cost == 0.5
    assert (context.run.progress, context.run.message) == (1, "Writing profiles: 1 of 1")


def test_a_profile_is_rewritten_only_when_an_item_changes(
    session: Session, context: RunContext, models: FakeModels
) -> None:
    models.answer = lambda prompt: PROFILE
    acme = add_startup(session, "Acme")
    add_startup(session, "Globex")
    write(context)
    assert write(context) == "0 profiles written"
    assert len(models.prompts) == 2

    acme.items[0].updated_at = now() + timedelta(seconds=1)
    session.commit()
    write(context)
    assert len(models.prompts) == 3
    assert "Acme" in models.prompts[-1]


def test_a_failed_profile_is_tried_again_next_time(
    session: Session, context: RunContext, models: FakeModels
) -> None:
    models.answer = lambda prompt: {} if "Globex" in prompt else PROFILE
    add_startup(session, "Acme")
    globex = add_startup(session, "Globex")
    assert write(context).startswith("1 profile written, 1 failed (first one: Globex: ")
    assert globex.updated_at is None

    models.answer = lambda prompt: PROFILE
    assert write(context) == "1 profile written"
    assert globex.updated_at


@pytest.mark.parametrize("amount", [1e30, float("inf")])
def test_an_absurd_amount_only_fails_its_own_profile(
    session: Session, context: RunContext, models: FakeModels, amount: float
) -> None:
    models.answer = lambda prompt: (
        PROFILE | {"total_raised": amount} if "Acme" in prompt else PROFILE
    )
    models.cost = 0
    acme = add_startup(session, "Acme")
    others = [add_startup(session, f"Startup {n}") for n in range(10)]
    assert write(context).startswith("10 profiles written, 1 failed (first one: Acme: ")
    assert acme.updated_at is None
    assert all(startup.updated_at for startup in others)


def test_reaching_the_cap_keeps_the_profiles_already_paid_for(
    session: Session, context: RunContext, models: FakeModels
) -> None:
    models.answer = lambda prompt: PROFILE
    models.cost = 1
    startups = [add_startup(session, f"Startup {n}") for n in range(20)]
    with pytest.raises(RunError, match="spending cap"):
        write(context)
    written = [startup for startup in startups if startup.updated_at]
    assert 0 < len(written) < 20
    assert context.run.llm_cost == len(written) == len(models.prompts)


def test_a_run_can_be_limited(
    session: Session, context: RunContext, models: FakeModels, monkeypatch: pytest.MonkeyPatch
) -> None:
    models.answer = lambda prompt: PROFILE
    monkeypatch.setenv("IDEATOR_MAX_PROFILES", "2")
    for n in range(3):
        add_startup(session, f"Startup {n}")
    assert write(context) == "2 profiles written"
    assert write(context) == "1 profile written"


def test_closed_companies_are_left_out(
    session: Session, context: RunContext, models: FakeModels
) -> None:
    add_startup(session, "Acme").active = False
    session.commit()
    assert write(context) == "0 profiles written"


def test_an_amount_without_a_known_currency_is_left_out(
    session: Session, context: RunContext, models: FakeModels
) -> None:
    models.answer = lambda prompt: PROFILE | {"total_raised_currency": "XXX"}
    acme = add_startup(session, "Acme")
    write(context)
    assert acme.total_raised is None


@pytest.mark.parametrize(
    "changes",
    [{"hq_country": "UK"}, {"markets_served": ["Europe"]}, {"vertical": "x"}, {"one_liner": ""}],
)
def test_invalid_profiles(changes: dict) -> None:
    Profile.model_validate(PROFILE)
    with pytest.raises(ValidationError):
        Profile.model_validate(PROFILE | changes)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("YC F26", "YC F26"),
        ("YC Fall 2026", "YC F26"),
        ("Y Combinator W26", "YC W26"),
        ("Y Combinator Spring 2026 (P26)", "YC X26"),
        ("YC X26 (spring)", "YC X26"),
        ("YC SP26", "YC X26"),
        ("YC Su26", "YC S26"),
        ("Y Combinator (Summer 2026)", "YC S26"),
        ("Y Combinator's Winter 2026 batch", "YC W26"),
        ("YC Batch: Spring 2026", "YC X26"),
        ("YCombinator Spring '26", "YC X26"),
        ("YC 2026 Spring", "YC X26"),
        ("Unknown", None),
        ("YC", "YC"),
        ("Techstars Winter 2026", "Techstars Winter 2026"),
        (None, None),
    ],
)
def test_batches_have_a_single_name(name: str | None, expected: str | None) -> None:
    assert Profile.model_validate(PROFILE | {"incubator": name}).incubator == expected


def test_placeholders_are_left_out() -> None:
    profile = Profile.model_validate(PROFILE | {"pricing": "Unknown.", "distribution": "N/A"})
    assert (profile.pricing, profile.distribution) == (None, None)


def test_embeddings_are_computed_when_missing_or_outdated(
    session: Session, context: RunContext, models: FakeModels, monkeypatch: pytest.MonkeyPatch
) -> None:
    models.answer = lambda prompt: PROFILE
    acme = add_startup(session, "Acme")
    asyncio.run(compute_embeddings(context))
    assert acme.embedding is None  # It has no profile yet.

    write(context)
    assert asyncio.run(compute_embeddings(context)) is None
    assert acme.embedding is not None
    assert np.frombuffer(acme.embedding, dtype=np.float32).shape == (4,)
    assert acme.embedding_model == get_config().embeddings.model

    models.embedding = TestEmbeddingModel(dimensions=3)
    asyncio.run(compute_embeddings(context))
    assert len(acme.embedding) == 4 * 4  # Unchanged.

    acme.embedding_model = "older/model"
    session.commit()
    asyncio.run(compute_embeddings(context))
    assert len(acme.embedding) == 3 * 4

    acme.items[0].updated_at = now() + timedelta(seconds=1)
    session.commit()
    write(context)
    assert acme.embedding is None


def test_an_amount_given_in_millions_is_refused(
    session: Session, context: RunContext, models: FakeModels
) -> None:
    amounts = iter([6.7, 6_700_000])
    models.answer = lambda prompt: (
        PROFILE | {"total_raised": next(amounts), "total_raised_currency": "EUR"}
    )
    acme = add_startup(session, "Acme")
    assert write(context) == "1 profile written"
    assert acme.total_raised == 6_700_000

import asyncio
import json
from dataclasses import replace

import httpx2
import pydantic_ai.models
import pytest
from pydantic import BaseModel, Field
from pydantic_ai.embeddings import EmbeddingResult, TestEmbeddingModel
from pydantic_ai.providers.openrouter import OpenRouterProvider

import config
import llm.client
from config import get_config
from errors import RunError
from llm import LLM, CallError, FoundPage, Research
from tests.fakes import FakeModels


class Answer(BaseModel):
    value: int = Field(ge=0)


@pytest.fixture
def costs() -> list[float]:
    return []


@pytest.fixture
def model(costs: list[float]) -> LLM:
    return LLM(cap=2, on_cost=costs.append)


def ask(model: LLM) -> Answer:
    return asyncio.run(model.generate("openai/any", Answer, "Instructions", "Prompt"))


def test_a_valid_answer(model: LLM, costs: list[float], models: FakeModels) -> None:
    models.answer = lambda prompt: {"value": 3}
    assert ask(model) == Answer(value=3)
    assert costs == [0.5]


def test_an_invalid_answer_is_retried_and_paid_for(
    model: LLM, costs: list[float], models: FakeModels
) -> None:
    answers = iter([{"value": -1}, {"value": 1}])
    models.answer = lambda prompt: next(answers)
    assert ask(model) == Answer(value=1)
    assert costs == [0.5, 0.5]


def test_answers_that_stay_invalid(model: LLM, costs: list[float], models: FakeModels) -> None:
    models.answer = lambda prompt: {"value": -1}
    with pytest.raises(CallError):
        ask(model)
    assert costs == [0.5] * 3


def test_the_cap_also_stops_retries(costs: list[float], models: FakeModels) -> None:
    models.answer = lambda prompt: {"value": -1}
    with pytest.raises(RunError, match=r"spending cap of \$1.00"):
        ask(LLM(cap=1, on_cost=costs.append))
    assert costs == [0.5, 0.5]


def test_an_unknown_cost_stops_the_run(model: LLM, models: FakeModels) -> None:
    models.answer = lambda prompt: {"value": 1}
    models.cost = None
    with pytest.raises(RunError, match="did not report a cost"):
        ask(model)


@pytest.fixture
def openrouter(monkeypatch: pytest.MonkeyPatch):
    """Answers the requests sent to OpenRouter, to test how its real responses are read."""

    def answer(status: int, body: dict | str) -> list[str]:
        sent: list[str] = []

        def respond(request: httpx2.Request) -> httpx2.Response:
            sent.append(request.content.decode())
            return httpx2.Response(
                status, text=json.dumps(body), headers={"content-type": "application/json"}
            )

        transport = httpx2.MockTransport(respond)
        http_client = httpx2.AsyncClient(transport=transport)
        provider = OpenRouterProvider(api_key="test", http_client=http_client)
        provider.client.max_retries = 0
        monkeypatch.setattr(llm.client, "openrouter", lambda: provider)
        return sent

    monkeypatch.setattr(pydantic_ai.models, "ALLOW_MODEL_REQUESTS", True)
    return answer


@pytest.mark.parametrize(
    ("status", "error"),
    [(401, RunError), (402, RunError), (404, RunError), (429, CallError), (500, CallError)],
)
def test_errors_that_every_call_would_meet_stop_the_run(
    model: LLM, openrouter, status: int, error: type[Exception]
) -> None:
    openrouter(status, {"error": {"code": status, "message": "Refused"}})
    with pytest.raises(error):
        ask(model)
    with pytest.raises(error):
        asyncio.run(model.embed(["text"]))


@pytest.mark.parametrize("body", [{"error": {"code": 502, "message": "Down"}}, {"data": []}, "?"])
def test_embeddings_without_a_usable_answer(model: LLM, openrouter, body: dict | str) -> None:
    openrouter(200, body)
    with pytest.raises(CallError):
        asyncio.run(model.embed(["text"]))


@pytest.mark.parametrize("vector", [None, [], ["a", "b"], [0.5, float("nan")], [0.5]])
def test_invalid_embeddings(model: LLM, monkeypatch, models: FakeModels, vector: object) -> None:
    async def embed(texts: list[str], **_: object) -> EmbeddingResult:
        result = await TestEmbeddingModel().embed(texts, input_type="document")
        return replace(result, embeddings=[vector, [0.5, 0.5]])

    monkeypatch.setattr(models.embedding, "embed", embed)
    with pytest.raises(CallError, match="invalid embedding|unusable"):
        asyncio.run(model.embed(["one", "two"]))


def test_the_cost_reported_by_openrouter_is_used(
    model: LLM, costs: list[float], openrouter
) -> None:
    call = {"name": "final_result", "arguments": '{"value": 7}'}
    message = {
        "role": "assistant",
        "content": None,
        "tool_calls": [{"id": "1", "type": "function", "function": call}],
    }
    openrouter(
        200,
        {
            "id": "1",
            "object": "chat.completion",
            "created": 1,
            "model": "any",
            "provider": "Any",
            "choices": [
                {
                    "index": 0,
                    "message": message,
                    "finish_reason": "tool_calls",
                    "native_finish_reason": "tool_calls",
                }
            ],
            "usage": {
                "prompt_tokens": 10,
                "completion_tokens": 5,
                "total_tokens": 15,
                "cost": 0.0123,
            },
        },
    )
    assert ask(model) == Answer(value=7)
    assert costs == [0.0123]


def test_the_cost_of_embeddings_is_computed(model: LLM, costs: list[float], openrouter) -> None:
    openrouter(
        200,
        {
            "object": "list",
            "model": "any",
            "data": [{"object": "embedding", "index": 0, "embedding": [0.1, 0.2]}],
            "usage": {"prompt_tokens": 1000, "total_tokens": 1000},
        },
    )
    assert asyncio.run(model.embed(["text"])) == [[0.1, 0.2]]
    price = get_config().embeddings.dollars_per_million_tokens
    assert costs == [pytest.approx(1000 * price / 1e6)]
    with pytest.raises(CallError, match="one embedding for each text"):
        asyncio.run(model.embed(["one", "two"]))


def test_embeddings_are_paid_by_token(model: LLM, costs: list[float], models: FakeModels) -> None:
    vectors = asyncio.run(model.embed(["one two", "three"]))
    assert [len(vector) for vector in vectors] == [4, 4]
    assert costs[0] > 0
    assert costs[0] < 100 * get_config().embeddings.dollars_per_million_tokens / 1e6
    model.spent = 2
    with pytest.raises(RunError, match="spending cap"):
        asyncio.run(model.embed(["one"]))
    assert isinstance(models.embedding, TestEmbeddingModel)


def test_a_missing_key(monkeypatch: pytest.MonkeyPatch) -> None:
    assert llm.client.openrouter()
    monkeypatch.delenv("OPENROUTER_API_KEY")
    monkeypatch.setattr(config, "dotenv_values", lambda path: {})
    with pytest.raises(RunError, match="OPENROUTER_API_KEY is missing"):
        llm.client.openrouter()


def test_research_returns_the_pages_found_once_each(
    model: LLM, costs: list[float], models: FakeModels
) -> None:
    models.notes = "Notes"
    models.pages = [
        {"url": "https://a.test/", "title": " A\n page", "content": "x" * 10_000},
        {"url": "https://a.test/", "title": "Again", "content": ""},
        {"url": "javascript:alert(1)", "title": "Not a page", "content": ""},
        {"url": "https://b.test/\ud83d"},
    ]
    research = asyncio.run(model.research("openai/any", "Instructions", "Prompt"))
    assert research.notes == "Notes"
    assert [(page.url, page.title) for page in research.pages] == [
        ("https://a.test/", "A page"),
        ("https://b.test/?", "https://b.test/?"),
    ]
    assert len(research.pages[0].excerpt) == get_config().web_search.characters_per_result
    assert costs == [0.5]


def answer_with_page(finish_reason: str) -> dict:
    """The answer of OpenRouter to a research that found one page."""
    page = {
        "url": "https://a.test/",
        "title": "A",
        # Cut in the middle of an emoji.
        "content": "Text \ud83d",
        "start_index": 0,
        "end_index": 0,
    }
    message = {
        "role": "assistant",
        "content": "Notes",
        "annotations": [{"type": "url_citation", "url_citation": page}],
    }
    choice = {
        "index": 0,
        "finish_reason": finish_reason,
        "native_finish_reason": finish_reason,
        "message": message,
    }
    return {
        "id": "1",
        "object": "chat.completion",
        "created": 1,
        "model": "openai/any",
        "provider": "OpenAI",
        "choices": [choice],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2, "cost": 0.25},
    }


def test_research_searches_the_web_through_openrouter(model: LLM, openrouter) -> None:
    sent = openrouter(200, answer_with_page("stop"))
    research = asyncio.run(model.research("openai/any", "Instructions", "Prompt"))
    assert research == Research("Notes", [FoundPage("https://a.test/", "A", "Text ?")])
    assert model.spent == 0.25
    [tool] = json.loads(sent[0])["tools"]
    limits = get_config().web_search
    expected = {
        "engine": "exa",
        "max_uses": limits.max_searches,
        "max_results": limits.results_per_search,
        "max_characters": limits.characters_per_result,
    }
    assert {key: tool["parameters"].get(key) for key in expected} == expected


@pytest.mark.parametrize("reason", ["length", "error", "content_filter"])
def test_a_research_that_was_cut_off_is_refused(model: LLM, openrouter, reason: str) -> None:
    openrouter(200, answer_with_page(reason))
    with pytest.raises(CallError):
        asyncio.run(model.research("openai/any", "Instructions", "Prompt"))


def test_an_answer_refused_by_the_check_is_retried(
    model: LLM, costs: list[float], models: FakeModels
) -> None:
    answers = iter([{"value": 1}, {"value": 2}])
    models.answer = lambda prompt: next(answers)

    def check(answer: Answer) -> str | None:
        return "Too low" if answer.value < 2 else None

    answer = asyncio.run(model.generate("openai/any", Answer, "", "Prompt", check=check))
    assert answer == Answer(value=2)
    assert costs == [0.5, 0.5]

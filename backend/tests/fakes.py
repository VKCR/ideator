"""Stand-ins for the real models."""

from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest
from pydantic_ai.embeddings import EmbeddingModel, TestEmbeddingModel
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.usage import RequestUsage

import llm.client

COST = 0.5


class FakeModels:
    """Answers every call with `answer`, which receives the prompt, at a cost of `cost` each.

    A research returns `notes` and `pages`.
    """

    def __init__(self) -> None:
        self.answer: Callable[[str], dict[str, Any]] = lambda prompt: {}
        self.cost: float | None = COST
        self.prompts: list[str] = []
        self.notes = ""
        self.pages: list[dict[str, str]] = []
        self.embedding: EmbeddingModel = TestEmbeddingModel(dimensions=4)

    def respond(self, messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        prompt = "\n".join(
            str(part.content) for part in messages[0].parts if part.part_kind == "user-prompt"
        )
        self.prompts.append(prompt)
        return ModelResponse(
            parts=[
                ToolCallPart(info.output_tools[0].name, self.answer(prompt))
                if info.output_tools
                else TextPart(self.notes)
            ],
            provider_details={
                "annotations": [
                    {"type": "url_citation", "url_citation": page} for page in self.pages
                ]
            },
            usage=RequestUsage(
                input_tokens=1,
                output_tokens=1,
                cost=None if self.cost is None else Decimal(str(self.cost)),
            ),
        )


@pytest.fixture
def models(monkeypatch: pytest.MonkeyPatch) -> FakeModels:
    fake = FakeModels()
    monkeypatch.setattr(
        llm.client, "chat_model", lambda name, provider: FunctionModel(fake.respond)
    )
    monkeypatch.setattr(llm.client, "embedding_model", lambda name, provider: fake.embedding)
    return fake

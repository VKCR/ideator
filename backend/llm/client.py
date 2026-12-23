"""Calls to OpenRouter through Pydantic AI."""

import math
from collections.abc import Callable, Sequence
from functools import cached_property
from typing import Any

from pydantic import BaseModel
from pydantic_ai import Agent
from pydantic_ai.embeddings import EmbeddingModel
from pydantic_ai.embeddings.openai import OpenAIEmbeddingModel
from pydantic_ai.exceptions import (
    AgentRunError,
    ModelAuthenticationError,
    ModelNotFoundError,
    ModelQuotaExceededError,
)
from pydantic_ai.messages import ModelMessage, ModelResponse
from pydantic_ai.models import Model, ModelRequestParameters
from pydantic_ai.models.openrouter import OpenRouterModel, OpenRouterModelSettings
from pydantic_ai.models.wrapper import WrapperModel
from pydantic_ai.providers.openrouter import OpenRouterProvider
from pydantic_ai.settings import ModelSettings

from config import get_config, openrouter_api_key
from errors import RunError

TIMEOUT_SECONDS = 180


class CallError(Exception):
    """A call that failed, or whose answer is unusable. Other calls may still work."""


class LLM:
    """Calls models on behalf of one run, and stops it when it reaches its spending cap.

    Its connections belong to the event loop of the first call, so every call must use the same one.
    """

    def __init__(self, cap: float, on_cost: Callable[[float], None]) -> None:
        self.cap = cap
        self.spent = 0.0
        self._on_cost = on_cost

    @cached_property
    def _provider(self) -> OpenRouterProvider:
        return openrouter()

    async def generate[T: BaseModel](
        self, model: str, output_type: type[T], instructions: str, prompt: str
    ) -> T:
        """Ask a model for an answer that fits the output type. An invalid answer is retried."""
        agent = Agent(
            _MeteredModel(chat_model(model, self._provider), self),
            output_type=output_type,
            instructions=instructions,
            retries=2,
        )
        try:
            result = await agent.run(prompt)
        except AgentRunError as error:
            raise _translate(error) from error
        return result.output

    async def embed(self, texts: Sequence[str]) -> list[Sequence[float]]:
        """Compute the embedding of each text, with the model set in the configuration."""
        config = get_config().embeddings
        model = embedding_model(config.model, self._provider)
        self.check_cap()
        try:
            result = await model.embed(list(texts), input_type="document")
        except AgentRunError as error:
            raise _translate(error) from error
        except Exception as error:
            # Pydantic AI doesn't check the answer, so one without embeddings, such as an error sent
            # with status 200, makes it fail in various ways.
            raise CallError(f"{config.model} gave an unusable answer: {error}") from error
        # Pydantic AI does not pass on the cost that OpenRouter reports for embeddings.
        tokens = result.usage.input_tokens
        self.add_cost(tokens * config.dollars_per_million_tokens / 1e6 if tokens else None)
        vectors = list(result.embeddings)
        if len(vectors) != len(texts):
            raise CallError(f"{config.model} did not return one embedding for each text")
        if not all(map(_is_vector, vectors)) or len(set(map(len, vectors))) > 1:
            raise CallError(f"{config.model} returned an invalid embedding")
        return vectors

    def check_cap(self) -> None:
        if self.spent >= self.cap:
            raise RunError(f"The run reached its spending cap of ${self.cap:.2f}")

    def add_cost(self, dollars: float | None) -> None:
        if dollars is None:
            raise RunError("OpenRouter did not report a cost, so the spending cap can't be applied")
        self.spent += dollars
        self._on_cost(dollars)


def _is_vector(vector: Any) -> bool:
    return (
        isinstance(vector, Sequence)
        and len(vector) > 0
        and all(isinstance(number, int | float) and math.isfinite(number) for number in vector)
    )


class _MeteredModel(WrapperModel):
    """Checks the cap before every request and adds the cost after it, retries included."""

    def __init__(self, wrapped: Model, llm: LLM) -> None:
        super().__init__(wrapped)
        self._llm = llm

    async def request(
        self,
        messages: list[ModelMessage],
        model_settings: ModelSettings | None,
        model_request_parameters: ModelRequestParameters,
    ) -> ModelResponse:
        self._llm.check_cap()
        response = await super().request(messages, model_settings, model_request_parameters)
        cost = response.usage.cost
        self._llm.add_cost(None if cost is None else float(cost))
        return response


def chat_model(name: str, provider: OpenRouterProvider) -> Model:
    settings = OpenRouterModelSettings(openrouter_usage={"include": True})
    return OpenRouterModel(name, provider=provider, settings=settings)


def embedding_model(name: str, provider: OpenRouterProvider) -> EmbeddingModel:
    return OpenAIEmbeddingModel(name, provider=provider)


def openrouter() -> OpenRouterProvider:
    key = openrouter_api_key()
    if not key:
        raise RunError("OPENROUTER_API_KEY is missing: add it to backend/.env")
    provider = OpenRouterProvider(api_key=key)
    # The client sends a request that fails or times out again, up to twice. Failed requests have no
    # known cost, so they don't count towards the cap.
    provider.client.timeout = TIMEOUT_SECONDS
    return provider


def _translate(error: AgentRunError) -> Exception:
    """Tell apart the errors that every other call would meet too, which must stop the run."""
    if isinstance(error, ModelAuthenticationError):
        return RunError(f"OpenRouter refused the API key: {error}")
    if isinstance(error, ModelQuotaExceededError):
        return RunError(f"The OpenRouter account is out of credits: {error}")
    if isinstance(error, ModelNotFoundError):
        return RunError(f"Unknown model, check config.toml: {error}")
    return CallError(str(error))

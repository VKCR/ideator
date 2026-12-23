"""Calls to OpenRouter through Pydantic AI."""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import cached_property
from typing import Any

from pydantic import BaseModel
from pydantic_ai import Agent, ModelRetry, WebSearchTool
from pydantic_ai.capabilities import NativeTool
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


@dataclass(frozen=True)
class FoundPage:
    """A page found by a web search, with the part of its text that the search returned."""

    url: str
    title: str
    excerpt: str


@dataclass(frozen=True)
class Research:
    notes: str
    pages: list[FoundPage]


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
        self,
        model: str,
        output_type: type[T],
        instructions: str,
        prompt: str,
        check: Callable[[T], str | None] = lambda _: None,
    ) -> T:
        """Ask a model for an answer that fits the output type. An invalid answer is retried.

        `check` looks for what the type can't express, and returns what is wrong for the model.
        """
        agent = Agent(
            _MeteredModel(chat_model(model, self._provider), self),
            output_type=output_type,
            instructions=instructions,
            retries=2,
        )

        @agent.output_validator
        def validate(answer: T) -> T:
            if problem := check(answer):
                raise ModelRetry(problem)
            return answer

        try:
            result = await agent.run(prompt)
        except AgentRunError as error:
            raise _translate(error) from error
        return result.output

    async def research(self, model: str, instructions: str, prompt: str) -> Research:
        """Let a model search the web, and return its notes with every page it found."""
        config = get_config().web_search
        search = WebSearchTool(
            max_uses=config.max_searches,
            provider_settings={
                "openrouter": {
                    # The model provider's own search would not say which pages it found.
                    "engine": "exa",
                    "max_results": config.results_per_search,
                    "max_characters": config.characters_per_result,
                }
            },
        )
        agent = Agent(
            _MeteredModel(chat_model(model, self._provider), self),
            instructions=instructions,
            capabilities=[NativeTool(search)],
        )
        try:
            result = await agent.run(prompt)
        except AgentRunError as error:
            raise _translate(error) from error
        reason = result.response.finish_reason
        if reason in ("length", "error", "content_filter"):
            raise CallError(f"{model} stopped before the end of its research ({reason})")
        pages = _found_pages(result.all_messages(), config.characters_per_result)
        return Research(result.output, pages)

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


def _found_pages(messages: list[ModelMessage], characters: int) -> list[FoundPage]:
    """The pages that the searches returned, each one once."""
    pages: dict[str, FoundPage] = {}
    for message in messages:
        details = message.provider_details if isinstance(message, ModelResponse) else None
        for annotation in (details or {}).get("annotations", []):
            citation = annotation.get("url_citation") or {}
            url = _clean(citation.get("url") or "")
            if url.startswith(("http://", "https://")) and url not in pages:
                pages[url] = FoundPage(
                    url=url,
                    title=" ".join(_clean(citation.get("title") or url).split()),
                    excerpt=_clean(citation.get("content") or "").strip()[:characters],
                )
    return list(pages.values())


def _clean(text: str) -> str:
    """Replace the halves of characters left by a text that was cut, which can't be sent again."""
    return text.encode("utf-8", "replace").decode()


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

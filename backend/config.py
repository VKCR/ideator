"""Settings, read from config.toml and the environment."""

import os
import tomllib
from functools import cache
from pathlib import Path
from typing import Annotated

from dotenv import dotenv_values
from pydantic import (
    BaseModel,
    ConfigDict,
    NonNegativeFloat,
    PositiveFloat,
    PositiveInt,
    StringConstraints,
)

BACKEND_DIR = Path(__file__).parent
DEV_DATABASE = "data/dev.db"

# OpenRouter's names start with the provider, such as "anthropic/claude-haiku-5.5".
ModelName = Annotated[str, StringConstraints(pattern=r"^[^/\s]+/\S+$")]


class _Section(BaseModel):
    # A misspelled setting is an error rather than silently ignored.
    model_config = ConfigDict(extra="forbid", frozen=True)


class YCConfig(_Section):
    batches: PositiveInt


class NewsConfig(_Section):
    days: PositiveInt


class SpeedrunConfig(_Section):
    cohorts: PositiveInt


class SourcesConfig(_Section):
    yc: YCConfig
    speedrun: SpeedrunConfig
    eu_startups: NewsConfig
    alleywatch: NewsConfig


class ModelsConfig(_Section):
    profile: ModelName
    mine: ModelName
    assess: ModelName


class EmbeddingsConfig(_Section):
    model: ModelName
    dollars_per_million_tokens: NonNegativeFloat


class WebSearchConfig(_Section):
    max_searches: PositiveInt
    results_per_search: PositiveInt
    characters_per_result: PositiveInt


class SpendingCapsConfig(_Section):
    ingest: PositiveFloat
    mine: PositiveFloat
    assess: PositiveFloat


class Config(_Section):
    sources: SourcesConfig
    models: ModelsConfig
    embeddings: EmbeddingsConfig
    web_search: WebSearchConfig
    spending_caps: SpendingCapsConfig
    euro_rates: dict[str, PositiveFloat]


@cache
def get_config() -> Config:
    with (BACKEND_DIR / "config.toml").open("rb") as file:
        return Config.model_validate(tomllib.load(file))


def database_path() -> Path:
    """The database file: IDEATOR_DB, relative to backend/, or the development one by default."""
    return BACKEND_DIR / (os.environ.get("IDEATOR_DB") or DEV_DATABASE)


def openrouter_api_key() -> str | None:
    """The key, from the environment or else from backend/.env."""
    name = "OPENROUTER_API_KEY"
    return os.environ.get(name) or dotenv_values(BACKEND_DIR / ".env").get(name)


def max_profiles() -> int | None:
    """The most profiles an ingestion generates, from IDEATOR_MAX_PROFILES. Unlimited by default."""
    value = os.environ.get("IDEATOR_MAX_PROFILES")
    return int(value) if value else None

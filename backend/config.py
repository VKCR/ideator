"""Settings, read from config.toml and the environment."""

import os
import tomllib
from functools import cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, PositiveInt

BACKEND_DIR = Path(__file__).parent
DEV_DATABASE = "data/dev.db"


class _Section(BaseModel):
    # A misspelled setting is an error rather than silently ignored.
    model_config = ConfigDict(extra="forbid", frozen=True)


class YCConfig(_Section):
    batches: PositiveInt


class SourcesConfig(_Section):
    yc: YCConfig


class Config(_Section):
    sources: SourcesConfig


@cache
def get_config() -> Config:
    with (BACKEND_DIR / "config.toml").open("rb") as file:
        return Config.model_validate(tomllib.load(file))


def database_path() -> Path:
    """The database file: IDEATOR_DB, relative to backend/, or the development one by default."""
    return BACKEND_DIR / (os.environ.get("IDEATOR_DB") or DEV_DATABASE)

"""What every lens has in common."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any, ClassVar, Protocol

from pydantic import BaseModel
from sqlalchemy import select

from actions.base import RunContext
from db.models import Action, Market, Run, RunStatus, Startup

NOT_APPLICABLE = "Not applicable"


@dataclass(frozen=True)
class NewIdea:
    title: str
    pitch: str
    what_changed: str
    enabler: str
    inspirations: tuple[int, ...]
    target_market: Market = Market.WORLD
    # A trend is not a company to start, so it has none of these.
    problem: str = NOT_APPLICABLE
    customer: str = NOT_APPLICABLE
    business_model: str = NOT_APPLICABLE
    distribution: str = NOT_APPLICABLE


@dataclass
class Mined:
    """The ideas found, and what went wrong along the way."""

    ideas: list[NewIdea] = field(default_factory=list)
    # Ideas that could not be written. The others are still good.
    failures: list[str] = field(default_factory=list)
    # What stopped the lens before the end, such as its spending cap.
    error: Exception | None = None
    # What else the user should know, such as why there is no idea.
    note: str = ""


@dataclass(frozen=True)
class Skipped:
    """There is nothing new to draw ideas from."""

    reason: str


class Lens[P: BaseModel](Protocol):
    name: ClassVar[str]
    label: ClassVar[str]
    description: ClassVar[str]
    # Shown as a form, from their JSON Schema.
    Params: type[P]

    async def run(self, context: RunContext, params: P, force: bool) -> Mined | Skipped:
        """Look for ideas. Saving them is left to the Mine action."""
        ...


def dump_params(params: BaseModel) -> dict[str, Any]:
    """The parameters as stored in a run."""
    return params.model_dump(mode="json", exclude_none=True)


def find_failed_runs(context: RunContext, lens: str, params: BaseModel) -> set[int]:
    """The runs that failed with the same parameters since the last one that succeeded."""
    runs = context.session.scalars(
        select(Run)
        .where(Run.action == Action.MINE, Run.status.in_((RunStatus.FAILED, RunStatus.SUCCEEDED)))
        .order_by(Run.id.desc())
    )
    wanted = dump_params(params)
    failed: set[int] = set()
    for run in runs:
        if run.params["lens"] != lens or run.params["params"] != wanted:
            continue
        if run.status == RunStatus.SUCCEEDED:
            break
        failed.add(run.id)
    return failed


def nothing_changed(
    context: RunContext, lens: str, params: BaseModel, startups: Iterable[Startup]
) -> bool:
    """Whether the same run already succeeded and none of the startups has changed since."""
    runs = context.session.scalars(
        select(Run)
        .where(Run.action == Action.MINE, Run.status == RunStatus.SUCCEEDED)
        .order_by(Run.id.desc())
    )
    wanted = dump_params(params)
    for run in runs:
        if run.params["lens"] == lens and run.params["params"] == wanted:
            since = run.started_at
            return since is not None and all(
                startup.updated_at is not None and startup.updated_at <= since
                for startup in startups
            )
    return False

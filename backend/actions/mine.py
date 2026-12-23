"""Mine: call a lens, then save the ideas it finds."""

import asyncio
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

from actions.base import Outcome, RunContext
from db.models import Idea, Startup
from errors import RunError
from lenses import LENSES
from lenses.base import Mined, NewIdea, Skipped, dump_params


class Params(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lens: str
    # Those the lens declares.
    params: dict[str, Any] = {}
    # Look for ideas even if nothing has changed since the last run.
    force: bool = False

    @model_validator(mode="after")
    def _check_params(self) -> Self:
        lens = LENSES.get(self.lens)
        if lens is None:
            raise ValueError(f"Unknown lens: {self.lens}")
        try:
            # Filled in with the default values, so that identical runs are recognised.
            self.params = dump_params(lens.Params.model_validate(self.params))
        except ValidationError as error:
            raise ValueError(
                "; ".join(
                    f"{'.'.join(str(part) for part in detail['loc'])}: {detail['msg']}"
                    for detail in error.errors()
                )
            ) from None
        return self


def run(context: RunContext, params: dict[str, Any]) -> Outcome:
    options = Params.model_validate(params)
    lens = LENSES[options.lens]
    lens_params = lens.Params.model_validate(options.params)
    result = asyncio.run(lens.run(context, lens_params, options.force))
    if isinstance(result, Skipped):
        return Outcome(result.reason, skipped=True)

    for idea in result.ideas:
        context.session.add(_to_row(context, lens.name, idea))
    message = _describe(result)
    context.report(1, message)
    # The run fails even if it saved some ideas, so that the same run can be launched again.
    if isinstance(result.error, RunError):
        raise RunError(f"{result.error}. {message}")
    if result.error:
        raise result.error
    if result.failures:
        raise RunError(message)
    return Outcome(message)


def _to_row(context: RunContext, lens: str, idea: NewIdea) -> Idea:
    values = vars(idea) | {
        "inspirations": [context.session.get_one(Startup, id) for id in idea.inspirations],
        "sources": [page.model_dump() for page in idea.sources],
    }
    return Idea(run=context.run, lens=lens, **values)


def _describe(mined: Mined) -> str:
    count = len(mined.ideas)
    message = f"{count} idea{'' if count == 1 else 's'} written"
    if mined.failures:
        message += f", {len(mined.failures)} failed (first one: {mined.failures[0][:300]})"
    if mined.note:
        message += f". {mined.note}"
    return message

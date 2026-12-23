"""What every action has in common."""

from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property
from typing import Any

from sqlalchemy.orm import Session

from config import get_config
from db.models import Run
from llm import LLM


@dataclass(frozen=True)
class Outcome:
    message: str
    skipped: bool = False


@dataclass
class RunContext:
    """What the worker gives an action.

    An action must not call a website or a model while the session has unsaved changes: SQLite would
    keep the API from writing in the meantime.
    """

    session: Session
    run: Run

    @cached_property
    def llm(self) -> LLM:
        """The models, limited by the spending cap of the action."""
        cap = getattr(get_config().spending_caps, self.run.action)
        return LLM(cap, on_cost=self._add_cost)

    def _add_cost(self, dollars: float) -> None:
        self.run.llm_cost += dollars
        self.session.commit()

    def report(self, progress: float, message: str) -> None:
        """Show the run's progress, from 0 to 1. This also saves the action's work so far."""
        self.run.progress = progress
        self.run.message = message
        self.session.commit()


ActionFunction = Callable[[RunContext, dict[str, Any]], Outcome]

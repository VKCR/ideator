"""What every action has in common."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from db.models import Run


@dataclass(frozen=True)
class Outcome:
    message: str
    skipped: bool = False


class ActionError(Exception):
    """A failure whose message is enough for the user to understand it."""


@dataclass
class RunContext:
    """What the worker gives an action.

    An action must not call a website or a model while the session has unsaved changes: SQLite would
    keep the API from writing in the meantime.
    """

    session: Session
    run: Run

    def report(self, progress: float, message: str) -> None:
        """Show the run's progress, from 0 to 1. This also saves the action's work so far."""
        self.run.progress = progress
        self.run.message = message
        self.session.commit()


ActionFunction = Callable[[RunContext, dict[str, Any]], Outcome]

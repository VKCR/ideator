"""The registry of actions, by the name stored in each run."""

from actions import ingest
from actions.base import ActionFunction
from db.models import Action

ACTIONS: dict[Action, ActionFunction] = {Action.INGEST: ingest.run}

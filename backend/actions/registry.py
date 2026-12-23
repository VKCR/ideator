"""The registry of actions, by the name stored in each run."""

from actions import assess, ingest, mine
from actions.base import ActionFunction
from db.models import Action

ACTIONS: dict[Action, ActionFunction] = {
    Action.INGEST: ingest.run,
    Action.MINE: mine.run,
    Action.ASSESS: assess.run,
}

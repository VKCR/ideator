"""Takes queued runs and executes them, one at a time and oldest first."""

import logging

from sqlalchemy import select, update

from actions.base import Outcome, RunContext
from actions.registry import ACTIONS
from db.models import Run, RunStatus, now
from db.session import new_session
from errors import RunError

logger = logging.getLogger(__name__)

INTERRUPTED = "Interrupted: the worker stopped before the end of the run"


def fail_interrupted_runs() -> None:
    """Mark as failed the runs that a crash left running. Only for when the worker starts."""
    with new_session() as session:
        session.execute(
            update(Run)
            .where(Run.status == RunStatus.RUNNING)
            .values(status=RunStatus.FAILED, error=INTERRUPTED, finished_at=now())
        )
        session.commit()


def execute_next_run() -> bool:
    """Execute the oldest queued run. Returns whether there was one."""
    with new_session() as session:
        run = session.scalar(select(Run).where(Run.status == RunStatus.QUEUED).order_by(Run.id))
        if run is None:
            return False
        run.status = RunStatus.RUNNING
        run.started_at = now()
        session.commit()
        logger.info("Run %s started: %s %s", run.id, run.action, run.params)

        try:
            outcome = ACTIONS[run.action](RunContext(session, run), run.params)
            _finish(run, outcome)
            session.commit()
        except Exception as error:
            logger.exception("Run %s failed", run.id)
            session.rollback()
            _fail(run, error)
            session.commit()
        except BaseException:
            # The worker is being stopped.
            session.rollback()
            run.status = RunStatus.FAILED
            run.error = INTERRUPTED
            run.finished_at = now()
            session.commit()
            raise
        logger.info("Run %s %s", run.id, run.status)
        return True


def _finish(run: Run, outcome: Outcome) -> None:
    run.status = RunStatus.SKIPPED if outcome.skipped else RunStatus.SUCCEEDED
    run.progress = 1
    run.message = outcome.message
    run.finished_at = now()


def _fail(run: Run, error: Exception) -> None:
    run.status = RunStatus.FAILED
    run.error = str(error) if isinstance(error, RunError) else f"{type(error).__name__}: {error}"
    run.finished_at = now()

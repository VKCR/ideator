from typing import Any

import pytest
from sqlalchemy.orm import Session

from actions.base import ActionFunction, Outcome, RunContext
from actions.registry import ACTIONS
from db.models import Action, Run, RunStatus, SourceSetting
from errors import RunError
from worker.runner import execute_next_run, fail_interrupted_runs


def queue(session: Session, **params: Any) -> Run:
    run = Run(action=Action.INGEST, params=params)
    session.add(run)
    session.commit()
    return run


@pytest.fixture
def use(monkeypatch: pytest.MonkeyPatch):
    def replace(action: ActionFunction) -> None:
        monkeypatch.setitem(ACTIONS, Action.INGEST, action)

    return replace


def test_nothing_to_do() -> None:
    assert not execute_next_run()


def test_runs_are_executed_oldest_first(session: Session, use) -> None:
    seen = []

    def action(context: RunContext, params: dict[str, Any]) -> Outcome:
        seen.append(params["n"])
        return Outcome("Done")

    use(action)
    runs = [queue(session, n=n) for n in (1, 2)]
    assert execute_next_run() and execute_next_run() and not execute_next_run()
    assert seen == [1, 2]
    session.expire_all()
    for run in runs:
        assert (run.status, run.progress, run.message) == (RunStatus.SUCCEEDED, 1, "Done")
        assert run.started_at and run.finished_at and run.started_at <= run.finished_at


def test_progress_is_visible_during_the_run(session: Session, use) -> None:
    run = queue(session)

    def action(context: RunContext, params: dict[str, Any]) -> Outcome:
        context.report(0.4, "Working")
        session.expire_all()
        assert (run.status, run.progress, run.message) == (RunStatus.RUNNING, 0.4, "Working")
        return Outcome("Nothing changed", skipped=True)

    use(action)
    execute_next_run()
    session.expire_all()
    assert (run.status, run.error) == (RunStatus.SKIPPED, None)


@pytest.mark.parametrize(
    ("error", "shown"),
    [(RunError("Site is down"), "Site is down"), (KeyError("x"), "KeyError: 'x'")],
)
def test_a_failed_run_keeps_its_error(session: Session, use, error: Exception, shown: str) -> None:
    run = queue(session)

    def action(context: RunContext, params: dict[str, Any]) -> Outcome:
        context.report(0.5, "Half way")
        context.session.add(SourceSetting(name="unsaved", enabled=True))
        raise error

    use(action)
    assert execute_next_run()
    session.expire_all()
    assert (run.status, run.progress, run.error) == (RunStatus.FAILED, 0.5, shown)
    assert run.finished_at
    assert session.get(SourceSetting, "unsaved") is None


def test_stopping_the_worker_fails_the_current_run(session: Session, use) -> None:
    run = queue(session)

    def action(context: RunContext, params: dict[str, Any]) -> Outcome:
        raise KeyboardInterrupt

    use(action)
    with pytest.raises(KeyboardInterrupt):
        execute_next_run()
    session.expire_all()
    assert run.status == RunStatus.FAILED
    assert run.error and "Interrupted" in run.error


def test_runs_left_by_a_crash_are_failed_at_startup(session: Session) -> None:
    crashed, queued = queue(session), queue(session)
    crashed.status = RunStatus.RUNNING
    session.commit()
    fail_interrupted_runs()
    session.expire_all()
    assert crashed.status == RunStatus.FAILED
    assert crashed.error and "Interrupted" in crashed.error
    assert queued.status == RunStatus.QUEUED

from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, text

from actions import assess, ingest, mine
from api.deps import IdPath, Page, PagingDep, SessionDep
from db.models import Action, Idea, Run, RunStatus

router = APIRouter(prefix="/runs", tags=["runs"])


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    action: Action
    params: dict[str, Any]
    status: RunStatus
    progress: float
    message: str | None
    error: str | None
    llm_cost: float
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class IngestRequest(BaseModel):
    action: Literal[Action.INGEST]
    params: ingest.Params = ingest.Params()


class MineRequest(BaseModel):
    action: Literal[Action.MINE]
    params: mine.Params


class AssessRequest(BaseModel):
    action: Literal[Action.ASSESS]
    params: assess.Params


LaunchRequest = Annotated[
    IngestRequest | MineRequest | AssessRequest, Field(discriminator="action")
]


@router.post(
    "",
    status_code=201,
    responses={
        404: {"description": "Unknown idea"},
        409: {"description": "Already queued or running"},
    },
)
def launch_run(request: LaunchRequest, session: SessionDep) -> RunOut:
    if isinstance(request, AssessRequest) and not session.get(Idea, request.params.idea):
        raise HTTPException(404, "Unknown idea")
    params = request.params.model_dump(mode="json", exclude_none=True)
    # Hold the write lock, so that two identical requests can't both find nothing.
    session.execute(text("BEGIN IMMEDIATE"))
    unfinished = session.scalars(
        select(Run).where(
            Run.action == request.action,
            Run.status.in_([RunStatus.QUEUED, RunStatus.RUNNING]),
        )
    )
    if any(run.params == params for run in unfinished):
        raise HTTPException(409, "The same run is already queued or running")
    run = Run(action=request.action, params=params)
    session.add(run)
    session.commit()
    return RunOut.model_validate(run)


@router.get("")
def list_runs(
    session: SessionDep,
    paging: PagingDep,
    action: Annotated[list[Action] | None, Query()] = None,
    status: Annotated[list[RunStatus] | None, Query()] = None,
) -> Page[RunOut]:
    """Runs, most recent first."""
    query = select(Run)
    if action:
        query = query.where(Run.action.in_(action))
    if status:
        query = query.where(Run.status.in_(status))
    total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    runs = session.scalars(query.order_by(Run.id.desc()).limit(paging.limit).offset(paging.offset))
    return Page(items=[RunOut.model_validate(run) for run in runs], total=total)


@router.get("/{run_id}", responses={404: {"description": "Unknown run"}})
def get_run(run_id: IdPath, session: SessionDep) -> RunOut:
    run = session.get(Run, run_id)
    if run is None:
        raise HTTPException(404, "Unknown run")
    return RunOut.model_validate(run)

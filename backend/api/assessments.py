from collections.abc import Sequence
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import AliasPath, BaseModel, ConfigDict, Field
from sqlalchemy import ColumnElement, case, func, select
from sqlalchemy.orm import InstrumentedAttribute, joinedload

from actions.report import StoredReport
from api.deps import MAX_INTEGER, IdPath, Page, PagingDep, SearchQuery, SessionDep
from api.search import matches
from db.models import Assessment, Competition, Confidence, Idea, Market, Verdict

router = APIRouter(prefix="/assessments", tags=["assessments"])


class AssessedIdea(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str


class AssessmentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    idea: AssessedIdea
    target_market: Market
    verdict: Verdict
    confidence: Confidence
    competition: Competition
    rationale: str = Field(validation_alias=AliasPath("report", "rationale"))
    created_at: datetime


class AssessmentDetail(AssessmentSummary):
    run_id: int
    report: StoredReport


class AssessmentSort(StrEnum):
    NEWEST = "newest"
    VERDICT = "verdict"


def _rank(column: InstrumentedAttribute[Any], order: Sequence[StrEnum]) -> ColumnElement[int]:
    return case({value.value: rank for rank, value in enumerate(order)}, value=column)


_ORDER = {
    AssessmentSort.NEWEST: (),
    # The best ideas first, starting with those that are the most certain.
    AssessmentSort.VERDICT: (
        _rank(Assessment.verdict, [Verdict.PROMISING, Verdict.UNCERTAIN, Verdict.WEAK]),
        _rank(Assessment.confidence, [Confidence.HIGH, Confidence.MEDIUM, Confidence.LOW]),
    ),
}


@router.get("")
def list_assessments(
    session: SessionDep,
    paging: PagingDep,
    q: SearchQuery = "",
    target_market: Market | None = None,
    verdict: Verdict | None = None,
    confidence: Confidence | None = None,
    competition: Competition | None = None,
    run_id: Annotated[int | None, Query(ge=1, le=MAX_INTEGER)] = None,
    sort: Annotated[AssessmentSort, Query()] = AssessmentSort.NEWEST,
) -> Page[AssessmentSummary]:
    query = select(Assessment).join(Assessment.idea).where(matches(q, Idea.title, Idea.pitch))
    for column, value in (
        (Assessment.target_market, target_market),
        (Assessment.verdict, verdict),
        (Assessment.confidence, confidence),
        (Assessment.competition, competition),
        (Assessment.run_id, run_id),
    ):
        if value:
            query = query.where(column == value)
    total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    assessments = session.scalars(
        query.options(joinedload(Assessment.idea))
        .order_by(*_ORDER[sort], Assessment.id.desc())
        .limit(paging.limit)
        .offset(paging.offset)
    )
    return Page(
        items=[AssessmentSummary.model_validate(assessment) for assessment in assessments],
        total=total,
    )


@router.get("/{assessment_id}", responses={404: {"description": "Unknown assessment"}})
def get_assessment(assessment_id: IdPath, session: SessionDep) -> AssessmentDetail:
    assessment = session.get(Assessment, assessment_id)
    if assessment is None:
        raise HTTPException(404, "Unknown assessment")
    return AssessmentDetail.model_validate(assessment)

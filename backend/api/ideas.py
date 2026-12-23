from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import AliasPath, BaseModel, ConfigDict, Field
from sqlalchemy import and_, func, select
from sqlalchemy.orm import selectinload

from api.deps import MAX_INTEGER, IdPath, Page, PagingDep, SearchQuery, SessionDep
from api.search import matches
from citations import CitedPage
from db.models import Assessment, Confidence, Idea, Market, Verdict

router = APIRouter(prefix="/ideas", tags=["ideas"])


class InspirationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    one_liner: str | None


class IdeaAssessment(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    target_market: Market
    verdict: Verdict
    confidence: Confidence
    created_at: datetime


class IdeaSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lens: str
    title: str
    pitch: str
    target_market: Market
    created_at: datetime = Field(validation_alias=AliasPath("run", "created_at"))
    inspirations: list[InspirationOut]
    latest_assessment: IdeaAssessment | None


class IdeaDetail(IdeaSummary):
    run_id: int
    what_changed: str
    problem: str
    customer: str
    business_model: str
    distribution: str
    enabler: str
    # The web pages it relies on, if its lens searched the web.
    sources: list[CitedPage]
    # Newest first.
    assessments: list[IdeaAssessment]


class IdeaSort(StrEnum):
    NEWEST = "newest"
    TITLE = "title"


_ORDER = {IdeaSort.NEWEST: Idea.id.desc(), IdeaSort.TITLE: func.lower(Idea.title)}


@router.get("")
def list_ideas(
    session: SessionDep,
    paging: PagingDep,
    q: SearchQuery = "",
    lens: str | None = None,
    target_market: Market | None = None,
    verdict: Verdict | Literal["not_assessed"] | None = None,
    run_id: Annotated[int | None, Query(ge=1, le=MAX_INTEGER)] = None,
    sort: Annotated[IdeaSort, Query()] = IdeaSort.NEWEST,
) -> Page[IdeaSummary]:
    query = select(Idea).where(matches(q, Idea.title, Idea.pitch, Idea.problem, Idea.customer))
    for column, value in (
        (Idea.lens, lens),
        (Idea.target_market, target_market),
        (Idea.run_id, run_id),
    ):
        if value:
            query = query.where(column == value)
    if verdict == "not_assessed":
        query = query.where(~Idea.assessments.any())
    elif verdict:
        latest = select(func.max(Assessment.id)).group_by(Assessment.idea_id)
        query = query.where(
            Idea.assessments.any(and_(Assessment.id.in_(latest), Assessment.verdict == verdict))
        )
    total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    ideas = session.scalars(
        query.options(
            *(selectinload(one) for one in (Idea.run, Idea.inspirations, Idea.assessments))
        )
        .order_by(_ORDER[sort], Idea.id.desc())
        .limit(paging.limit)
        .offset(paging.offset)
    )
    return Page(items=[IdeaSummary.model_validate(idea) for idea in ideas], total=total)


@router.get("/{idea_id}", responses={404: {"description": "Unknown idea"}})
def get_idea(idea_id: IdPath, session: SessionDep) -> IdeaDetail:
    idea = session.get(Idea, idea_id)
    if idea is None:
        raise HTTPException(404, "Unknown idea")
    return IdeaDetail.model_validate(idea)

from datetime import date, datetime
from enum import StrEnum
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import InstrumentedAttribute

from api.deps import IdPath, Page, PagingDep, SessionDep
from db.models import FundingStage, RevenueStage, Startup, Vertical

router = APIRouter(prefix="/startups", tags=["startups"])


class StartupSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    domain: str | None
    active: bool
    one_liner: str | None
    vertical: Vertical | None
    hq_country: str | None
    incubator: str | None
    funding_stage: FundingStage
    total_raised: int | None
    last_funded_at: date | None
    revenue_stage: RevenueStage
    updated_at: datetime


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: str
    url: str
    published_at: datetime | None
    updated_at: datetime


class StartupDetail(StartupSummary):
    aliases: list[str]
    markets_served: list[str]
    founded_year: int | None
    problem: str | None
    customer: str | None
    business_model: str | None
    pricing: str | None
    distribution: str | None
    enabler: str | None
    items: list[ItemOut]


class StartupFilters(BaseModel):
    """The values found in the profiles, for the filters that have no fixed list."""

    countries: list[str]
    incubators: list[str]


class StartupSort(StrEnum):
    UPDATED = "updated"
    NAME = "name"
    FUNDED = "funded"
    RAISED = "raised"


_ORDER = {
    StartupSort.UPDATED: Startup.updated_at.desc(),
    StartupSort.NAME: func.lower(Startup.name),
    StartupSort.FUNDED: Startup.last_funded_at.desc().nulls_last(),
    StartupSort.RAISED: Startup.total_raised.desc().nulls_last(),
}

# A startup is shown once its profile is written.
_HAS_PROFILE = Startup.updated_at.is_not(None)


@router.get("")
def list_startups(
    session: SessionDep,
    paging: PagingDep,
    q: Annotated[str, Query(max_length=200)] = "",
    vertical: Vertical | None = None,
    country: str | None = None,
    incubator: str | None = None,
    funding_stage: FundingStage | None = None,
    revenue_stage: RevenueStage | None = None,
    sort: Annotated[StartupSort, Query()] = StartupSort.UPDATED,
) -> Page[StartupSummary]:
    query = select(Startup).where(_HAS_PROFILE)
    alias = func.json_each(Startup.aliases).table_valued("value")
    for word in q.split():
        query = query.where(
            or_(
                *(
                    column.icontains(word, autoescape=True)
                    for column in (
                        Startup.name,
                        Startup.one_liner,
                        Startup.problem,
                        Startup.customer,
                    )
                ),
                exists().select_from(alias).where(alias.c.value.icontains(word, autoescape=True)),
            )
        )
    for column, value in (
        (Startup.vertical, vertical),
        (Startup.hq_country, country),
        (Startup.incubator, incubator),
        (Startup.funding_stage, funding_stage),
        (Startup.revenue_stage, revenue_stage),
    ):
        if value:
            query = query.where(column == value)
    total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    startups = session.scalars(
        query.order_by(_ORDER[sort], Startup.id.desc()).limit(paging.limit).offset(paging.offset)
    )
    return Page(items=[StartupSummary.model_validate(startup) for startup in startups], total=total)


@router.get("/filters")
def list_filters(session: SessionDep) -> StartupFilters:
    def values(column: InstrumentedAttribute[str | None]) -> list[str]:
        query = select(column).where(_HAS_PROFILE, column.is_not(None)).distinct().order_by(column)
        return [value for value in session.scalars(query) if value]

    return StartupFilters(
        countries=values(Startup.hq_country), incubators=values(Startup.incubator)
    )


@router.get("/{startup_id}", responses={404: {"description": "Unknown startup"}})
def get_startup(startup_id: IdPath, session: SessionDep) -> StartupDetail:
    startup = session.get(Startup, startup_id)
    if startup is None or startup.updated_at is None:
        raise HTTPException(404, "Unknown startup")
    return StartupDetail.model_validate(startup)

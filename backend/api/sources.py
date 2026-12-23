from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select

from api.deps import SessionDep
from db.models import RawItem, SourceSetting
from sources import SOURCES
from sources.base import Source

router = APIRouter(prefix="/sources", tags=["sources"])


class SourceOut(BaseModel):
    name: str
    label: str
    description: str
    enabled: bool
    item_count: int
    # When an item was last added or changed.
    last_change_at: datetime | None


class SourceUpdate(BaseModel):
    enabled: bool


@router.get("")
def list_sources(session: SessionDep) -> list[SourceOut]:
    return [_describe(source, session) for source in SOURCES.values()]


@router.patch("/{name}", responses={404: {"description": "Unknown source"}})
def update_source(name: str, update: SourceUpdate, session: SessionDep) -> SourceOut:
    source = SOURCES.get(name)
    if source is None:
        raise HTTPException(404, "Unknown source")
    session.merge(SourceSetting(name=name, enabled=update.enabled))
    session.commit()
    return _describe(source, session)


def _describe(source: Source, session: SessionDep) -> SourceOut:
    setting = session.get(SourceSetting, source.name)
    count, last_change_at = session.execute(
        select(func.count(), func.max(RawItem.updated_at)).where(RawItem.source == source.name)
    ).one()
    return SourceOut(
        name=source.name,
        label=source.label,
        description=source.description,
        # A source is switched on until the user decides otherwise.
        enabled=setting is None or setting.enabled,
        item_count=count,
        last_change_at=last_change_at,
    )

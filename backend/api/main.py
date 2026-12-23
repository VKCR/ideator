"""The HTTP API: uv run uvicorn api.main:app --reload"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from api import assessments, ideas, lenses, runs, sources, startups
from db.session import check_schema


@asynccontextmanager
async def _lifespan(_: FastAPI) -> AsyncIterator[None]:
    check_schema()
    yield


app = FastAPI(title="Ideator", lifespan=_lifespan)
app.include_router(runs.router)
app.include_router(sources.router)
app.include_router(startups.router)
app.include_router(lenses.router)
app.include_router(ideas.router)
app.include_router(assessments.router)

"""The content of an assessment, as written by the model and stored in the database."""

from collections.abc import Iterator
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from db.models import Competition, Confidence, Verdict

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


def _unique(numbers: list[int]) -> list[int]:
    return list(dict.fromkeys(numbers))


Citations = Annotated[
    list[int],
    AfterValidator(_unique),
    Field(description="Numbers of the pages that support it"),
]
RequiredCitations = Annotated[Citations, Field(min_length=1)]


class Finding(BaseModel):
    """A fact found on the web."""

    text: Text = Field(description="One or two sentences")
    pages: RequiredCitations


class Argument(BaseModel):
    """A step of the reasoning. It cites pages for the facts it relies on."""

    text: Text = Field(description="One or two sentences")
    pages: Citations


class Competitor(BaseModel):
    name: Text
    description: Text = Field(description="What it does, and how close it is to the idea")
    stage: Text | None = Field(description="Its stage, size or funding, only if a page says it")
    pages: RequiredCitations


class LocalCompetition(BaseModel):
    rating: Competition = Field(
        description="none: nobody does it. weak: only a few, distant or small companies. "
        "crowded: several established companies do the same"
    )
    summary: Text = Field(description="Two or three sentences that explain the rating")
    companies: list[Competitor] = Field(description="Closest first, 8 at most")


class MarketSize(BaseModel):
    estimate: Text = Field(
        description="An order of magnitude of what customers could pay each year, such as "
        "“€50–100M a year”"
    )
    reasoning: list[Argument] = Field(
        min_length=1, description="How the estimate is reached, one step at a time"
    )


class Report(BaseModel):
    """Due diligence on a startup idea in its target market."""

    competition: LocalCompetition
    blockers: list[Finding] = Field(description="What makes it hard to bring to this market")
    enablers: list[Finding] = Field(description="What makes it easier or more timely there")
    market: MarketSize
    risks: list[Argument] = Field(min_length=1, description="The main reasons it might fail")
    verdict: Verdict
    confidence: Confidence = Field(description="How far the pages found support the verdict")
    rationale: Text = Field(description="One paragraph that explains the verdict")

    def citations(self) -> Iterator[int]:
        parts = (
            *self.competition.companies,
            *self.blockers,
            *self.enablers,
            *self.market.reasoning,
            *self.risks,
        )
        for part in parts:
            yield from part.pages


class CitedPage(BaseModel):
    number: int
    title: str
    url: str


class StoredReport(Report):
    """The report with the pages it cites. The numbers are those the model was given."""

    sources: list[CitedPage]

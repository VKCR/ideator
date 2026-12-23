"""The database tables, described in doc/DATABASE.md."""

from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, Column, DateTime, Enum, ForeignKey, MetaData, Table, Text, true
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator


class UTCDateTime(TypeDecorator[datetime]):
    """Stores datetimes in UTC and returns them with their timezone, which SQLite drops."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Datetimes must have a timezone")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        return None if value is None else value.replace(tzinfo=UTC)


def now() -> datetime:
    return datetime.now(UTC)


class Vertical(StrEnum):
    """The industries to choose from, so that startups can be filtered by them."""

    AGRICULTURE = "agriculture"
    AUTOMOTIVE = "automotive"
    BIOTECH_PHARMA = "biotech_pharma"
    CLIMATE_ENERGY = "climate_energy"
    CONSTRUCTION = "construction"
    CONSUMER = "consumer"
    CYBERSECURITY = "cybersecurity"
    DEFENSE_SPACE = "defense_space"
    DEVELOPER_TOOLS = "developer_tools"
    EDUCATION = "education"
    FINANCE = "finance"
    FOOD_HOSPITALITY = "food_hospitality"
    GOVERNMENT = "government"
    HEALTHCARE = "healthcare"
    HR_RECRUITING = "hr_recruiting"
    INSURANCE = "insurance"
    LEGAL = "legal"
    LOGISTICS = "logistics"
    MANUFACTURING = "manufacturing"
    MARKETING_SALES = "marketing_sales"
    MEDIA_ENTERTAINMENT = "media_entertainment"
    REAL_ESTATE = "real_estate"
    RETAIL_ECOMMERCE = "retail_ecommerce"
    ROBOTICS_HARDWARE = "robotics_hardware"
    TRAVEL = "travel"
    CROSS_INDUSTRY = "cross_industry"
    OTHER = "other"


class Market(StrEnum):
    FRANCE = "france"
    EU = "eu"
    WORLD = "world"


class FundingStage(StrEnum):
    UNKNOWN = "unknown"
    BOOTSTRAPPED = "bootstrapped"
    PRE_SEED = "pre_seed"
    SEED = "seed"
    SERIES_A = "series_a"
    SERIES_B_OR_LATER = "series_b_or_later"


class RevenueStage(StrEnum):
    UNKNOWN = "unknown"
    PRE_REVENUE = "pre_revenue"
    POST_REVENUE = "post_revenue"
    PROFITABLE = "profitable"


class Verdict(StrEnum):
    PROMISING = "promising"
    UNCERTAIN = "uncertain"
    WEAK = "weak"


class Confidence(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Competition(StrEnum):
    NONE = "none"
    WEAK = "weak"
    CROWDED = "crowded"


class Action(StrEnum):
    INGEST = "ingest"
    MINE = "mine"
    ASSESS = "assess"


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"


def _enum(enum: type[StrEnum]) -> Enum:
    """An enum stored as its value, in a text column."""
    return Enum(
        enum,
        native_enum=False,
        create_constraint=False,
        length=32,
        values_callable=lambda members: [member.value for member in members],
    )


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    type_annotation_map = {
        str: Text,
        datetime: UTCDateTime,
        list[str]: JSON,
        dict[str, Any]: JSON,
        list[dict[str, Any]]: JSON,
        **{
            enum: _enum(enum)
            for enum in (
                Market,
                FundingStage,
                RevenueStage,
                Verdict,
                Confidence,
                Competition,
                Action,
                RunStatus,
            )
        },
    }


startup_items = Table(
    "startup_items",
    Base.metadata,
    Column("startup_id", ForeignKey("startups.id"), primary_key=True),
    Column("item_id", ForeignKey("raw_items.id"), primary_key=True, index=True),
)

idea_startups = Table(
    "idea_startups",
    Base.metadata,
    Column("idea_id", ForeignKey("ideas.id"), primary_key=True),
    Column("startup_id", ForeignKey("startups.id"), primary_key=True, index=True),
)


class RawItem(Base):
    __tablename__ = "raw_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(index=True)
    url: Mapped[str] = mapped_column(unique=True)
    content: Mapped[str]
    published_at: Mapped[datetime | None]
    updated_at: Mapped[datetime]

    startups: Mapped[list["Startup"]] = relationship(
        secondary=startup_items, back_populates="items"
    )


class Startup(Base):
    __tablename__ = "startups"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    aliases: Mapped[list[str]] = mapped_column(default=list)
    domain: Mapped[str | None] = mapped_column(index=True)
    # Whether the company is still in business, as far as its sources know.
    active: Mapped[bool] = mapped_column(default=True, server_default=true())

    hq_country: Mapped[str | None]
    markets_served: Mapped[list[str]] = mapped_column(default=list)
    founded_year: Mapped[int | None]
    one_liner: Mapped[str | None]
    problem: Mapped[str | None]
    customer: Mapped[str | None]
    vertical: Mapped[str | None]
    business_model: Mapped[str | None]
    pricing: Mapped[str | None]
    distribution: Mapped[str | None]
    enabler: Mapped[str | None]
    incubator: Mapped[str | None]
    funding_stage: Mapped[FundingStage] = mapped_column(default=FundingStage.UNKNOWN)
    total_raised: Mapped[int | None]
    last_funded_at: Mapped[date | None]
    revenue_stage: Mapped[RevenueStage] = mapped_column(default=RevenueStage.UNKNOWN)

    embedding: Mapped[bytes | None]
    embedding_model: Mapped[str | None]
    # Empty until the first profile is generated.
    updated_at: Mapped[datetime | None] = mapped_column(index=True)

    items: Mapped[list[RawItem]] = relationship(secondary=startup_items, back_populates="startups")
    ideas: Mapped[list["Idea"]] = relationship(
        secondary=idea_startups, back_populates="inspirations", order_by="Idea.id.desc()"
    )


class Idea(Base):
    __tablename__ = "ideas"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id"), index=True)
    lens: Mapped[str]
    title: Mapped[str]
    pitch: Mapped[str]
    what_changed: Mapped[str]
    target_market: Mapped[Market]
    problem: Mapped[str]
    customer: Mapped[str]
    business_model: Mapped[str]
    distribution: Mapped[str]
    enabler: Mapped[str]
    # The web pages that the idea relies on, if its lens searched the web.
    sources: Mapped[list[dict[str, Any]]] = mapped_column(default=list, server_default="[]")

    run: Mapped["Run"] = relationship()
    inspirations: Mapped[list[Startup]] = relationship(
        secondary=idea_startups, back_populates="ideas"
    )
    assessments: Mapped[list["Assessment"]] = relationship(
        back_populates="idea", order_by="Assessment.id.desc()"
    )

    @property
    def latest_assessment(self) -> "Assessment | None":
        return self.assessments[0] if self.assessments else None


class Assessment(Base):
    __tablename__ = "assessments"

    id: Mapped[int] = mapped_column(primary_key=True)
    idea_id: Mapped[int] = mapped_column(ForeignKey("ideas.id"), index=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id"), index=True)
    target_market: Mapped[Market]
    verdict: Mapped[Verdict]
    confidence: Mapped[Confidence]
    competition: Mapped[Competition]
    report: Mapped[dict[str, Any]]
    created_at: Mapped[datetime] = mapped_column(default=now)

    idea: Mapped[Idea] = relationship(back_populates="assessments")
    run: Mapped["Run"] = relationship()


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    action: Mapped[Action]
    params: Mapped[dict[str, Any]]
    status: Mapped[RunStatus] = mapped_column(default=RunStatus.QUEUED, index=True)
    # From 0 to 1.
    progress: Mapped[float] = mapped_column(default=0.0)
    # What the run is doing or, once finished, what it did.
    message: Mapped[str | None]
    error: Mapped[str | None]
    # In US dollars.
    llm_cost: Mapped[float] = mapped_column(default=0.0)
    created_at: Mapped[datetime] = mapped_column(default=now)
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]


class SourceSetting(Base):
    __tablename__ = "sources"

    name: Mapped[str] = mapped_column(primary_key=True)
    enabled: Mapped[bool]

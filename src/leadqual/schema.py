"""Data contracts: what the LLM is allowed to return, and the lead record."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .config import canonical_city


class Intent(str, Enum):
    PROVIDE_INFO = "provide_info"
    QUESTION = "question"
    WANTS_HUMAN = "wants_human"
    NOT_INTERESTED = "not_interested"
    OTHER = "other"


class Status(str, Enum):
    IN_PROGRESS = "in_progress"
    QUALIFIED = "qualified"
    DISQUALIFIED = "disqualified"
    HANDOFF = "handoff"
    CLOSED = "closed"


PropertyType = Literal["residential", "commercial", "rural"]
Timeline = Literal["now", "3_months", "later"]


class Extraction(BaseModel):
    """What the LLM reads out of ONE lead message. It never sets status."""

    name: str | None = None
    city: str | None = None
    property_owner: bool | None = None
    monthly_bill_brl: int | None = Field(default=None, ge=0, le=1_000_000)
    property_type: PropertyType | None = None
    timeline: Timeline | None = None
    intent: Intent = Intent.OTHER
    question_topic: Literal["visit", "payback", "financing", "price"] | None = None

    @field_validator("name", "city")
    @classmethod
    def _strip(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        return v or None


class Lead(BaseModel):
    name: str | None = None
    city: str | None = None
    property_owner: bool | None = None
    monthly_bill_brl: int | None = None
    property_type: PropertyType | None = None
    timeline: Timeline | None = None

    def merge(self, ex: Extraction) -> Lead:
        """New non-null values win; unknowns never erase known facts."""
        data = self.model_dump()
        for key in data:
            value = getattr(ex, key, None)
            if value is not None:
                data[key] = value
        if data["city"]:
            data["city"] = canonical_city(data["city"])
        return Lead(**data)


class Decision(BaseModel):
    status: Status
    action: str  # e.g. "ask:city", "book_visit", "handoff", "disqualify:renter"
    reason: str | None = None

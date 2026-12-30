"""Shared aggregate result types for source profiling."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel


class IdentifierProfile(BaseModel):
    """Count distinct nonblank identifiers and repeats beyond their first occurrence.

    Repeats describe the source; whether they are errors depends on the field.
    """

    distinct_count: int
    duplicate_rows: int


class TimestampProfile(BaseModel):
    """Summarize nonblank timestamp parsing; blanks are counted separately."""

    valid_count: int = 0
    invalid_count: int = 0
    minimum: datetime | None = None
    maximum: datetime | None = None


class NumericProfile(BaseModel):
    """Exact summaries of valid nonblank values; invalid values are not summed."""

    valid_count: int = 0
    invalid_count: int = 0
    minimum: Decimal | None = None
    maximum: Decimal | None = None
    total: Decimal = Decimal("0")

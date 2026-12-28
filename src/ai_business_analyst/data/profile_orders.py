"""Inspect an Olist orders CSV without changing it or creating a warehouse."""

import argparse
import csv
import hashlib
from collections import Counter
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel

from ai_business_analyst.data.orders_schema import (
    ORDER_COLUMNS,
    TIMESTAMP_COLUMNS,
    TIMESTAMP_FORMAT,
    validate_order_columns,
)

CHRONOLOGY_RULES = {
    "approval_before_purchase": ("order_approved_at", "order_purchase_timestamp"),
    "carrier_handoff_before_purchase": (
        "order_delivered_carrier_date",
        "order_purchase_timestamp",
    ),
    "customer_delivery_before_purchase": (
        "order_delivered_customer_date",
        "order_purchase_timestamp",
    ),
    "customer_delivery_before_carrier_handoff": (
        "order_delivered_customer_date",
        "order_delivered_carrier_date",
    ),
    "estimated_delivery_before_purchase": (
        "order_estimated_delivery_date",
        "order_purchase_timestamp",
    ),
}
DELIVERED_DATE_CHECKS = {
    "delivered_without_valid_approval": "order_approved_at",
    "delivered_without_valid_carrier_handoff": "order_delivered_carrier_date",
    "delivered_without_valid_customer_delivery": "order_delivered_customer_date",
}


class IdentifierProfile(BaseModel):
    """Count distinct nonblank identifiers and repeats beyond their first occurrence."""

    distinct_count: int
    duplicate_rows: int


class TimestampProfile(BaseModel):
    """Summarize nonblank timestamp parsing; blanks are counted separately."""

    valid_count: int = 0
    invalid_count: int = 0
    minimum: datetime | None = None
    maximum: datetime | None = None


class OrdersProfile(BaseModel):
    """Aggregate inspection results, without source identifiers or individual rows."""

    source_file: str
    source_sha256: str
    columns: list[str]
    row_count: int
    null_counts: dict[str, int]
    identifiers: dict[str, IdentifierProfile]
    status_counts: dict[str, int]
    timestamps: dict[str, TimestampProfile]
    chronology_violations: dict[str, int]
    quality_flags: dict[str, int]


def _inspect_timestamp(value: str, summary: TimestampProfile) -> datetime | None:
    if not value.strip():
        return None
    try:
        parsed = datetime.strptime(value, TIMESTAMP_FORMAT)
    except ValueError:
        summary.invalid_count += 1
        return None
    summary.valid_count += 1
    if summary.minimum is None or parsed < summary.minimum:
        summary.minimum = parsed
    if summary.maximum is None or parsed > summary.maximum:
        summary.maximum = parsed
    return parsed


def profile_orders(csv_path: Path) -> OrdersProfile:
    """Read UTF-8 CSV records, report data anomalies, and reject malformed structure.

    Empty or whitespace-only cells count as nulls. Nonblank identifiers are kept
    exactly as written. Timestamp comparisons use naive source datetimes without
    assuming a timezone. Invalid values are reported rather than removed.
    """
    row_count = 0
    null_counts = dict.fromkeys(ORDER_COLUMNS, 0)
    identifiers: dict[str, Counter[str]] = {
        "order_id": Counter(),
        "customer_id": Counter(),
    }
    statuses: Counter[str] = Counter()
    timestamps = {column: TimestampProfile() for column in TIMESTAMP_COLUMNS}
    chronology = dict.fromkeys(CHRONOLOGY_RULES, 0)
    quality_flags = dict.fromkeys(DELIVERED_DATE_CHECKS, 0)

    with csv_path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        columns = validate_order_columns(next(reader, None))
        for record_number, values in enumerate(reader, start=2):
            if len(values) != len(columns):
                raise ValueError(
                    f"CSV record {record_number} has {len(values)} fields; "
                    f"expected {len(columns)}."
                )
            row = dict(zip(columns, values, strict=True))
            row_count += 1
            for column, value in row.items():
                if not value.strip():
                    null_counts[column] += 1
            for column, counts in identifiers.items():
                if row[column].strip():
                    counts[row[column]] += 1
            if row["order_status"].strip():
                statuses[row["order_status"]] += 1
            parsed = {
                column: _inspect_timestamp(row[column], timestamps[column])
                for column in TIMESTAMP_COLUMNS
            }
            for rule, (left_column, right_column) in CHRONOLOGY_RULES.items():
                left, right = parsed[left_column], parsed[right_column]
                if left is not None and right is not None and left < right:
                    chronology[rule] += 1
            if row["order_status"] == "delivered":
                for flag, column in DELIVERED_DATE_CHECKS.items():
                    if parsed[column] is None:
                        quality_flags[flag] += 1

    with csv_path.open("rb") as source:
        source_sha256 = hashlib.file_digest(source, "sha256").hexdigest()

    return OrdersProfile(
        source_file=csv_path.name,
        source_sha256=source_sha256,
        columns=columns,
        row_count=row_count,
        null_counts=null_counts,
        identifiers={
            column: IdentifierProfile(
                distinct_count=len(counts),
                duplicate_rows=sum(counts.values()) - len(counts),
            )
            for column, counts in identifiers.items()
        },
        status_counts=dict(sorted(statuses.items())),
        timestamps=timestamps,
        chronology_violations=chronology,
        quality_flags=quality_flags,
    )


def main() -> None:
    """Print aggregate inspection results as JSON for a supplied orders CSV."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path, help="Path to the original orders CSV.")
    arguments = parser.parse_args()
    try:
        profile = profile_orders(arguments.csv_path)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(2, f"error: {error}\n")
    print(profile.model_dump_json(indent=2))


if __name__ == "__main__":
    main()

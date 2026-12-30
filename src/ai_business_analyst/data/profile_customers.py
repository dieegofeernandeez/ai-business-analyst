"""Inspect an Olist customers CSV without changing it or accessing the warehouse."""

import argparse
import csv
import hashlib
import re
from collections import Counter
from pathlib import Path

from pydantic import BaseModel

from ai_business_analyst.data.customers_schema import (
    CUSTOMER_COLUMNS,
    validate_customer_columns,
)
from ai_business_analyst.data.profile_types import IdentifierProfile

_POSTAL_PREFIX_PATTERN = re.compile(r"[0-9]{5}")


class PostalPrefixProfile(BaseModel):
    """Inspect nonblank prefixes; leading zeroes are counted only for valid values."""

    valid_count: int
    invalid_count: int
    length_counts: dict[int, int]
    leading_zero_count: int


class CustomersProfile(BaseModel):
    """Aggregate source observations without individual records or identifiers."""

    source_file: str
    source_sha256: str
    columns: list[str]
    row_count: int
    null_counts: dict[str, int]
    identifiers: dict[str, IdentifierProfile]
    logical_customers_with_multiple_records: int
    maximum_records_per_logical_customer: int
    postal_prefixes: PostalPrefixProfile
    distinct_city_names: int
    state_counts: dict[str, int]


def profile_customers(csv_path: Path) -> CustomersProfile:
    """Read text values and report anomalies without correcting or dropping rows.

    Empty or whitespace-only cells count as nulls. Nonblank identifiers and
    location labels are compared exactly as written. Postal prefixes must contain
    exactly five ASCII digits. Repeated customer_unique_id values are descriptive
    observations, not duplicate customer_id errors or a repeat-purchase metric.
    """
    row_count = 0
    null_counts = dict.fromkeys(CUSTOMER_COLUMNS, 0)
    identifiers: dict[str, Counter[str]] = {
        "customer_id": Counter(),
        "customer_unique_id": Counter(),
    }
    valid_prefixes = 0
    invalid_prefixes = 0
    leading_zeroes = 0
    prefix_lengths: Counter[int] = Counter()
    city_names: set[str] = set()
    states: Counter[str] = Counter()

    with csv_path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        columns = validate_customer_columns(next(reader, None))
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

            prefix = row["customer_zip_code_prefix"]
            if prefix.strip():
                prefix_lengths[len(prefix)] += 1
                if _POSTAL_PREFIX_PATTERN.fullmatch(prefix):
                    valid_prefixes += 1
                    leading_zeroes += int(prefix.startswith("0"))
                else:
                    invalid_prefixes += 1
            if row["customer_city"].strip():
                city_names.add(row["customer_city"])
            if row["customer_state"].strip():
                states[row["customer_state"]] += 1

    with csv_path.open("rb") as source:
        source_sha256 = hashlib.file_digest(source, "sha256").hexdigest()
    logical_customer_counts = identifiers["customer_unique_id"]

    return CustomersProfile(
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
        logical_customers_with_multiple_records=sum(
            count > 1 for count in logical_customer_counts.values()
        ),
        maximum_records_per_logical_customer=max(
            logical_customer_counts.values(), default=0
        ),
        postal_prefixes=PostalPrefixProfile(
            valid_count=valid_prefixes,
            invalid_count=invalid_prefixes,
            length_counts=dict(sorted(prefix_lengths.items())),
            leading_zero_count=leading_zeroes,
        ),
        distinct_city_names=len(city_names),
        state_counts=dict(sorted(states.items())),
    )


def main() -> None:
    """Print aggregate customer inspection results as JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "csv_path", type=Path, help="Path to the original customers CSV."
    )
    arguments = parser.parse_args()
    try:
        profile = profile_customers(arguments.csv_path)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(2, f"error: {error}\n")
    print(profile.model_dump_json(indent=2))


if __name__ == "__main__":
    main()

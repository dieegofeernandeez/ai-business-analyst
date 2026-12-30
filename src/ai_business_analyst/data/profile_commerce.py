"""Profile item, product, or seller sources without changing originals."""

import argparse
import csv
import hashlib
import re
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel

from ai_business_analyst.data.commerce_schema import (
    SPECS,
    TIMESTAMP_FORMAT,
    get_commerce_spec,
    validate_commerce_columns,
)
from ai_business_analyst.data.numeric_contracts import (
    INTEGER_MAXIMUM,
    INTEGER_PATTERN,
    MONEY_MAXIMUM,
    MONEY_PATTERN,
)
from ai_business_analyst.data.profile_types import (
    IdentifierProfile,
    NumericProfile,
    TimestampProfile,
)


class CommerceProfile(BaseModel):
    """Aggregate-only observations for one allowlisted source."""

    table_name: str
    source_file: str
    source_sha256: str
    columns: list[str]
    row_count: int
    null_counts: dict[str, int]
    key: IdentifierProfile
    numbers: dict[str, NumericProfile]
    timestamps: dict[str, TimestampProfile]
    invalid_postal_prefixes: dict[str, int]


def profile_commerce(table: str, csv_path: Path) -> CommerceProfile:
    """Inspect formats and typed-key candidates without silently fixing values."""
    spec = get_commerce_spec(table)
    nulls = dict.fromkeys(spec.columns, 0)
    keys: Counter[tuple[str, ...]] = Counter()
    numbers = {column: NumericProfile() for column in (*spec.integers, *spec.money)}
    timestamps = {column: TimestampProfile() for column in spec.timestamps}
    postal = dict.fromkeys(spec.postal_prefixes, 0)
    row_count = 0
    with csv_path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        columns = validate_commerce_columns(table, next(reader, None))
        for record_number, values in enumerate(reader, start=2):
            if len(values) != len(columns):
                raise ValueError(
                    f"CSV record {record_number} has the wrong field count."
                )
            row = dict(zip(columns, values, strict=True))
            row_count += 1
            for column, value in row.items():
                if not value.strip():
                    nulls[column] += 1
            for column, summary in numbers.items():
                value = row[column]
                if not value.strip():
                    continue
                integer = column in spec.integers
                pattern = INTEGER_PATTERN if integer else MONEY_PATTERN
                if not re.fullmatch(pattern, value):
                    summary.invalid_count += 1
                    continue
                parsed = Decimal(value)
                maximum = INTEGER_MAXIMUM if integer else MONEY_MAXIMUM
                minimum = 1 if column == "order_item_id" else 0
                if not minimum <= parsed <= maximum:
                    summary.invalid_count += 1
                    continue
                summary.valid_count += 1
                summary.minimum = (
                    parsed if summary.minimum is None else min(summary.minimum, parsed)
                )
                summary.maximum = (
                    parsed if summary.maximum is None else max(summary.maximum, parsed)
                )
                summary.total += parsed
            key = tuple(
                str(int(Decimal(row[column])))
                if column in spec.integers
                and re.fullmatch(INTEGER_PATTERN, row[column])
                else row[column]
                for column in spec.key
            )
            if all(value.strip() for value in key):
                keys[key] += 1
            for column, summary in timestamps.items():
                if not row[column].strip():
                    continue
                try:
                    parsed_date = datetime.strptime(row[column], TIMESTAMP_FORMAT)
                except ValueError:
                    summary.invalid_count += 1
                    continue
                summary.valid_count += 1
                summary.minimum = (
                    parsed_date
                    if summary.minimum is None
                    else min(summary.minimum, parsed_date)
                )
                summary.maximum = (
                    parsed_date
                    if summary.maximum is None
                    else max(summary.maximum, parsed_date)
                )
            for column in postal:
                if row[column].strip() and not re.fullmatch(r"[0-9]{5}", row[column]):
                    postal[column] += 1
    with csv_path.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    return CommerceProfile(
        table_name=table,
        source_file=csv_path.name,
        source_sha256=digest,
        columns=columns,
        row_count=row_count,
        null_counts=nulls,
        key=IdentifierProfile(
            distinct_count=len(keys), duplicate_rows=sum(keys.values()) - len(keys)
        ),
        numbers=numbers,
        timestamps=timestamps,
        invalid_postal_prefixes=postal,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table", choices=SPECS)
    parser.add_argument("csv_path", type=Path)
    arguments = parser.parse_args()
    try:
        result = profile_commerce(arguments.table, arguments.csv_path)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(2, f"error: {error}\n")
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()

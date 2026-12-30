"""Inspect payment records without changing sources or accessing the warehouse."""

import argparse
import csv
import hashlib
import re
from collections import Counter
from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel

from ai_business_analyst.data.numeric_contracts import (
    INTEGER_MAXIMUM,
    INTEGER_PATTERN,
    MONEY_MAXIMUM,
    MONEY_PATTERN,
)
from ai_business_analyst.data.payments_schema import (
    PAYMENT_COLUMNS,
    PAYMENT_NUMERIC_COLUMNS,
    validate_payment_columns,
)
from ai_business_analyst.data.profile_types import IdentifierProfile, NumericProfile


class PaymentsProfile(BaseModel):
    """Aggregate observations; repeated order IDs are not duplicate payment keys."""

    source_file: str
    source_sha256: str
    columns: list[str]
    row_count: int
    null_counts: dict[str, int]
    order_ids: IdentifierProfile
    candidate_key: IdentifierProfile
    candidate_key_excluded_rows: int
    orders_with_multiple_payment_records: int
    maximum_payment_records_per_order: int
    payment_records_per_order_counts: dict[int, int]
    payment_type_counts: dict[str, int]
    numbers: dict[str, NumericProfile]
    installment_counts: dict[int, int]
    zero_value_records: int
    zero_installment_records: int


def _parse_number(value: str, column: str) -> Decimal | None:
    integer = column != "payment_value"
    pattern = INTEGER_PATTERN if integer else MONEY_PATTERN
    if not re.fullmatch(pattern, value):
        return None
    parsed = Decimal(value)
    minimum = 1 if column == "payment_sequential" else 0
    maximum = INTEGER_MAXIMUM if integer else MONEY_MAXIMUM
    return parsed if minimum <= parsed <= maximum else None


def profile_payments(csv_path: Path) -> PaymentsProfile:
    """Profile text and exact numbers, retaining blanks, zeros, and source labels.

    Candidate keys include only nonblank order IDs and valid positive integer
    sequence values, canonicalized numerically. Excluded key rows are explicit.
    Counts per order include every record with a nonblank order ID, even if its
    other fields are invalid. Installment counts describe fields, not payment rows.
    """
    row_count = 0
    null_counts = dict.fromkeys(PAYMENT_COLUMNS, 0)
    order_ids: Counter[str] = Counter()
    keys: Counter[tuple[str, int]] = Counter()
    excluded_keys = 0
    types: Counter[str] = Counter()
    numbers = {column: NumericProfile() for column in PAYMENT_NUMERIC_COLUMNS}
    installments: Counter[int] = Counter()
    zero_values = 0
    with csv_path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        columns = validate_payment_columns(next(reader, None))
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
            parsed_numbers: dict[str, Decimal] = {}
            for column, summary in numbers.items():
                value = row[column]
                if not value.strip():
                    continue
                parsed = _parse_number(value, column)
                if parsed is None:
                    summary.invalid_count += 1
                    continue
                parsed_numbers[column] = parsed
                summary.valid_count += 1
                summary.minimum = (
                    parsed if summary.minimum is None else min(summary.minimum, parsed)
                )
                summary.maximum = (
                    parsed if summary.maximum is None else max(summary.maximum, parsed)
                )
                summary.total += parsed
            order_id = row["order_id"]
            if order_id.strip():
                order_ids[order_id] += 1
            sequence = parsed_numbers.get("payment_sequential")
            if order_id.strip() and sequence is not None:
                keys[(order_id, int(sequence))] += 1
            else:
                excluded_keys += 1
            if row["payment_type"].strip():
                types[row["payment_type"]] += 1
            installment = parsed_numbers.get("payment_installments")
            if installment is not None:
                installments[int(installment)] += 1
            zero_values += int(parsed_numbers.get("payment_value") == Decimal("0"))
    with csv_path.open("rb") as source:
        source_sha256 = hashlib.file_digest(source, "sha256").hexdigest()
    return PaymentsProfile(
        source_file=csv_path.name,
        source_sha256=source_sha256,
        columns=columns,
        row_count=row_count,
        null_counts=null_counts,
        order_ids=IdentifierProfile(
            distinct_count=len(order_ids),
            duplicate_rows=sum(order_ids.values()) - len(order_ids),
        ),
        candidate_key=IdentifierProfile(
            distinct_count=len(keys), duplicate_rows=sum(keys.values()) - len(keys)
        ),
        candidate_key_excluded_rows=excluded_keys,
        orders_with_multiple_payment_records=sum(
            count > 1 for count in order_ids.values()
        ),
        maximum_payment_records_per_order=max(order_ids.values(), default=0),
        payment_records_per_order_counts=dict(
            sorted(Counter(order_ids.values()).items())
        ),
        payment_type_counts=dict(sorted(types.items())),
        numbers=numbers,
        installment_counts=dict(sorted(installments.items())),
        zero_value_records=zero_values,
        zero_installment_records=installments[0],
    )


def main() -> None:
    """Print the aggregate payments profile as JSON, with no source identifiers."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "csv_path", type=Path, help="Path to the original payments CSV."
    )
    arguments = parser.parse_args()
    try:
        result = profile_payments(arguments.csv_path)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(2, f"error: {error}\n")
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()

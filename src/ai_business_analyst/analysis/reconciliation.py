"""Exact per-order aggregation and coverage-aware comparison of recorded amounts."""

import argparse
from datetime import date
from decimal import Decimal
from importlib.resources import files
from pathlib import Path
from typing import Literal

import duckdb
from pydantic import BaseModel, TypeAdapter

ComparisonStatus = Literal[
    "matched",
    "different",
    "missing_items",
    "missing_payments",
    "missing_items_and_payments",
]


class OrderFinancials(BaseModel):
    order_id: str
    order_status: str
    purchase_month: date
    item_count: int
    payment_record_count: int
    item_value: Decimal | None
    freight_value: Decimal | None
    payment_value: Decimal | None
    payment_minus_items_and_freight: Decimal | None
    comparison_status: ComparisonStatus


class ReconciliationSummary(BaseModel):
    comparison_status: ComparisonStatus
    order_count: int
    item_count: int
    payment_record_count: int
    item_value: Decimal | None
    freight_value: Decimal | None
    payment_value: Decimal | None
    payment_minus_items_and_freight: Decimal | None


def reconciliation_sql(*, summary: bool) -> str:
    """Compose only application-owned SQL resources; accepts no generated SQL."""
    resources = files("ai_business_analyst.data").joinpath("sql", "marts")
    detail = (
        resources.joinpath("order_financials.sql")
        .read_text(encoding="utf-8")
        .rstrip()
        .removesuffix(";")
    )
    if not summary:
        return detail
    aggregate = resources.joinpath("reconciliation_summary.sql").read_text(
        encoding="utf-8"
    )
    return f"WITH order_financials AS ({detail}) {aggregate}"


def order_financials(database_path: Path) -> list[OrderFinancials]:
    with duckdb.connect(str(database_path), read_only=True) as connection:
        cursor = connection.execute(reconciliation_sql(summary=False))
        columns = [column[0] for column in cursor.description]
        return [
            OrderFinancials.model_validate(dict(zip(columns, row, strict=True)))
            for row in cursor.fetchall()
        ]


def reconciliation_summary(database_path: Path) -> list[ReconciliationSummary]:
    with duckdb.connect(str(database_path), read_only=True) as connection:
        cursor = connection.execute(reconciliation_sql(summary=True))
        columns = [column[0] for column in cursor.description]
        return [
            ReconciliationSummary.model_validate(dict(zip(columns, row, strict=True)))
            for row in cursor.fetchall()
        ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database",
        type=Path,
        default=Path("data/warehouse/ai_business_analyst.duckdb"),
    )
    args = parser.parse_args()
    try:
        result = reconciliation_summary(args.database)
    except (OSError, ValueError, duckdb.Error) as error:
        parser.exit(2, f"error: {error}\n")
    print(TypeAdapter(list[ReconciliationSummary]).dump_json(result, indent=2).decode())


if __name__ == "__main__":
    main()

"""Run the first explicitly defined monetary metric in read-only mode."""

import argparse
from datetime import date
from decimal import Decimal
from importlib.resources import files
from pathlib import Path

import duckdb
from pydantic import BaseModel


class MonthlyItemValue(BaseModel):
    purchase_month: date
    order_count: int
    item_count: int
    item_value: Decimal


def monthly_delivered_item_value(database_path: Path) -> list[MonthlyItemValue]:
    """Sum exact item prices by purchase month for delivered orders with items."""
    query = (
        files("ai_business_analyst.data")
        .joinpath("sql", "marts", "monthly_delivered_item_value.sql")
        .read_text(encoding="utf-8")
    )
    with duckdb.connect(str(database_path), read_only=True) as connection:
        cursor = connection.execute(query)
        assert cursor.description is not None
        columns = [column[0] for column in cursor.description]
        return [
            MonthlyItemValue.model_validate(dict(zip(columns, row, strict=True)))
            for row in cursor.fetchall()
        ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database",
        type=Path,
        default=Path("data/warehouse/ai_business_analyst.duckdb"),
    )
    arguments = parser.parse_args()
    try:
        result = monthly_delivered_item_value(arguments.database)
    except (OSError, ValueError, duckdb.Error) as error:
        parser.exit(2, f"error: {error}\n")
    print("[\n" + ",\n".join(row.model_dump_json(indent=2) for row in result) + "\n]")


if __name__ == "__main__":
    main()

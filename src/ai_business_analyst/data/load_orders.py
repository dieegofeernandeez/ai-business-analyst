"""Replace the typed orders snapshot in DuckDB within a single transaction."""

import argparse
import csv
from importlib.resources import files
from pathlib import Path

import duckdb
from pydantic import BaseModel

from ai_business_analyst.data.orders_schema import (
    ORDER_COLUMNS,
    TIMESTAMP_COLUMNS,
    TIMESTAMP_FORMAT,
    validate_order_columns,
)

# Match whitespace-only cells consistently with Python str.strip(), including
# Unicode separators and the control characters that Python considers whitespace.
_BLANK_PATTERN = r"[\s\p{Z}\x{000B}\x{0085}\x{001C}-\x{001F}]*"

_INSERT_ORDERS = """
    INSERT INTO staging.orders (
        order_id, customer_id, order_status, order_purchase_timestamp,
        order_approved_at, order_delivered_carrier_date,
        order_delivered_customer_date, order_estimated_delivery_date
    )
    SELECT
        order_id,
        customer_id,
        order_status,
        strptime(order_purchase_timestamp, ?),
        strptime(order_approved_at, ?),
        strptime(order_delivered_carrier_date, ?),
        strptime(order_delivered_customer_date, ?),
        strptime(order_estimated_delivery_date, ?)
    FROM _incoming_orders
"""


class OrdersLoadResult(BaseModel):
    """Summarize a successfully committed load without exposing source rows."""

    source_file: str
    database_path: str
    table_name: str = "staging.orders"
    row_count: int


def load_orders(csv_path: Path, database_path: Path) -> OrdersLoadResult:
    """Replace staging.orders atomically, retaining other database objects.

    Blank cells become NULL; nonblank text stays unchanged. Dates must parse in
    the declared source format. Duplicate order IDs, missing required values,
    malformed CSVs, and empty snapshots fail rather than silently dropping rows.
    Optional missing dates and chronological anomalies remain in the snapshot.
    """
    with csv_path.open(encoding="utf-8-sig", newline="") as source:
        columns = validate_order_columns(next(csv.reader(source, strict=True), None))

    source_path = csv_path.resolve()
    target_path = database_path.resolve()
    if source_path == target_path or (
        target_path.exists() and source_path.samefile(target_path)
    ):
        raise ValueError("Source CSV and database must be different files.")

    schema_sql = (
        files("ai_business_analyst.data")
        .joinpath("sql", "staging", "orders.sql")
        .read_text(encoding="utf-8")
    )
    target_path.parent.mkdir(parents=True, exist_ok=True)

    with duckdb.connect(str(target_path)) as connection:
        connection.execute("BEGIN TRANSACTION")
        try:
            incoming = connection.read_csv(
                str(source_path),
                header=True,
                auto_detect=False,
                columns=dict.fromkeys(columns, "VARCHAR"),
                delimiter=",",
                quotechar='"',
                escapechar='"',
                na_values="",
                null_padding=False,
                strict_mode=True,
                ignore_errors=False,
            )
            # Only application-owned column names and the fixed blank pattern are
            # interpolated. Source paths and CSV values never become SQL text.
            normalized = incoming.project(
                ", ".join(
                    f"CASE WHEN regexp_full_match({column}, '{_BLANK_PATTERN}') "
                    f"THEN NULL ELSE {column} END AS {column}"
                    for column in ORDER_COLUMNS
                )
            )
            connection.register("_incoming_orders", normalized)
            connection.execute(schema_sql)
            connection.execute(
                _INSERT_ORDERS, [TIMESTAMP_FORMAT] * len(TIMESTAMP_COLUMNS)
            )
            row = connection.execute("SELECT COUNT(*) FROM staging.orders").fetchone()
            assert row is not None
            if row[0] == 0:
                raise ValueError(
                    "Orders CSV has no data records; snapshot not replaced."
                )
            result = OrdersLoadResult(
                source_file=csv_path.name,
                database_path=str(database_path),
                row_count=row[0],
            )
            connection.execute("COMMIT")
        except Exception:
            connection.execute("ROLLBACK")
            raise

    return result


def main() -> None:
    """Load a local CSV and print the committed result as JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path, help="Path to the original orders CSV.")
    parser.add_argument(
        "--database",
        type=Path,
        default=Path("data/warehouse/ai_business_analyst.duckdb"),
        help="DuckDB file; only staging.orders is replaced.",
    )
    arguments = parser.parse_args()
    try:
        result = load_orders(arguments.csv_path, arguments.database)
    except (OSError, ValueError, csv.Error, duckdb.Error) as error:
        parser.exit(2, f"error: {error}\n")
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()

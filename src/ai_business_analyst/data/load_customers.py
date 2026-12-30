"""Replace typed customers atomically and retain valid references from orders."""

import argparse
import csv
from importlib.resources import files
from pathlib import Path

import duckdb
from pydantic import BaseModel

from ai_business_analyst.data.csv_ingestion import (
    read_normalized_csv,
    resolve_ingestion_paths,
)
from ai_business_analyst.data.customers_schema import validate_customer_columns
from ai_business_analyst.data.relationships import validate_order_customer_references

_INSERT_CUSTOMERS = """
    INSERT INTO staging.customers (
        customer_id, customer_unique_id, customer_zip_code_prefix,
        customer_city, customer_state
    )
    SELECT
        customer_id, customer_unique_id, customer_zip_code_prefix,
        customer_city, customer_state
    FROM _incoming_customers
"""


class CustomersLoadResult(BaseModel):
    """Summarize committed rows and whether existing order links were checked."""

    source_file: str
    database_path: str
    table_name: str = "staging.customers"
    row_count: int
    order_references_checked: bool


def load_customers(csv_path: Path, database_path: Path) -> CustomersLoadResult:
    """Replace customers in one transaction, rejecting broken order references.

    Required blanks, duplicate record IDs, invalid prefix formats, malformed CSVs,
    and empty snapshots fail. Logical customer identifiers may repeat. If orders
    is not loaded yet, the reference check is explicitly reported as deferred.
    """
    with csv_path.open(encoding="utf-8-sig", newline="") as source:
        columns = validate_customer_columns(next(csv.reader(source, strict=True), None))
    source_path, target_path = resolve_ingestion_paths(csv_path, database_path)
    schema_sql = (
        files("ai_business_analyst.data")
        .joinpath("sql", "staging", "customers.sql")
        .read_text(encoding="utf-8")
    )
    target_path.parent.mkdir(parents=True, exist_ok=True)

    with duckdb.connect(str(target_path)) as connection:
        connection.execute("BEGIN TRANSACTION")
        try:
            incoming = read_normalized_csv(connection, source_path, columns)
            connection.register("_incoming_customers", incoming)
            connection.execute(schema_sql)
            connection.execute(_INSERT_CUSTOMERS)
            row = connection.execute(
                "SELECT COUNT(*) FROM staging.customers"
            ).fetchone()
            assert row is not None
            if row[0] == 0:
                raise ValueError(
                    "Customers CSV has no data records; snapshot not replaced."
                )
            references_checked = validate_order_customer_references(connection)
            result = CustomersLoadResult(
                source_file=csv_path.name,
                database_path=str(database_path),
                row_count=row[0],
                order_references_checked=references_checked,
            )
            connection.execute("COMMIT")
        except Exception:
            connection.execute("ROLLBACK")
            raise

    return result


def main() -> None:
    """Load a local customers CSV and print the committed result as JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "csv_path", type=Path, help="Path to the original customers CSV."
    )
    parser.add_argument(
        "--database",
        type=Path,
        default=Path("data/warehouse/ai_business_analyst.duckdb"),
        help="DuckDB file; only staging.customers is replaced.",
    )
    arguments = parser.parse_args()
    try:
        result = load_customers(arguments.csv_path, arguments.database)
    except (OSError, ValueError, csv.Error, duckdb.Error) as error:
        parser.exit(2, f"error: {error}\n")
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()

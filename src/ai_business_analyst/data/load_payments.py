"""Replace the payment snapshot atomically, retaining exact cents and references."""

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
from ai_business_analyst.data.numeric_contracts import INTEGER_PATTERN, MONEY_PATTERN
from ai_business_analyst.data.payments_schema import validate_payment_columns
from ai_business_analyst.data.relationships import validate_warehouse_references


class PaymentsLoadResult(BaseModel):
    source_file: str
    database_path: str
    table_name: str = "staging.order_payments"
    row_count: int
    reference_checks: dict[str, bool]


def load_payments(csv_path: Path, database_path: Path) -> PaymentsLoadResult:
    """Require orders, reject rounding, and validate the graph before commit."""
    with csv_path.open(encoding="utf-8-sig", newline="") as source:
        columns = validate_payment_columns(next(csv.reader(source, strict=True), None))
    source_path, target_path = resolve_ingestion_paths(csv_path, database_path)
    schema = (
        files("ai_business_analyst.data")
        .joinpath("sql", "staging", "order_payments.sql")
        .read_text(encoding="utf-8")
    )
    target_path.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(target_path)) as connection:
        connection.execute("BEGIN TRANSACTION")
        try:
            if not connection.execute(
                "SELECT COUNT(*) FROM information_schema.tables "
                "WHERE table_schema='staging' AND table_name='orders'"
            ).fetchall()[0][0]:
                raise ValueError("Load required parent table orders first.")
            source = read_normalized_csv(connection, source_path, columns)
            connection.register("_payment_input", source)
            connection.execute(
                "CREATE TEMP TABLE _payment_source AS SELECT * FROM _payment_input"
            )
            for column in (
                "payment_sequential",
                "payment_installments",
                "payment_value",
            ):
                pattern = (
                    MONEY_PATTERN if column == "payment_value" else INTEGER_PATTERN
                )
                count = connection.execute(
                    f"SELECT COUNT(*) FROM _payment_source WHERE {column} IS NOT NULL "
                    f"AND NOT regexp_full_match({column}, ?)",
                    [pattern],
                ).fetchone()[0]
                if count:
                    raise ValueError(
                        f"Invalid numeric format in {column}: {count}; "
                        "load not committed."
                    )
            connection.execute(schema)
            connection.execute("""
                INSERT INTO staging.order_payments
                SELECT order_id, CAST(payment_sequential AS INTEGER), payment_type,
                    CAST(payment_installments AS INTEGER),
                    CAST(payment_value AS DECIMAL(18,2))
                FROM _payment_source
            """)
            count = connection.execute(
                "SELECT COUNT(*) FROM staging.order_payments"
            ).fetchone()[0]
            if count == 0:
                raise ValueError("Source has no data records; snapshot not replaced.")
            checks = validate_warehouse_references(connection)
            result = PaymentsLoadResult(
                source_file=csv_path.name,
                database_path=str(database_path),
                row_count=count,
                reference_checks=checks,
            )
            connection.execute("COMMIT")
        except Exception:
            connection.execute("ROLLBACK")
            raise
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path)
    parser.add_argument(
        "--database",
        type=Path,
        default=Path("data/warehouse/ai_business_analyst.duckdb"),
    )
    args = parser.parse_args()
    try:
        result = load_payments(args.csv_path, args.database)
    except (OSError, ValueError, csv.Error, duckdb.Error) as error:
        parser.exit(2, f"error: {error}\n")
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()

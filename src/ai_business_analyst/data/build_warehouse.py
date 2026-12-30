"""Build six snapshots privately, then publish to a new local database path."""

import argparse
import csv
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
from pydantic import BaseModel

from ai_business_analyst.data.load_commerce import load_commerce
from ai_business_analyst.data.load_customers import load_customers
from ai_business_analyst.data.load_orders import load_orders
from ai_business_analyst.data.load_payments import load_payments
from ai_business_analyst.data.relationships import validate_warehouse_references

TABLES = ("customers", "orders", "products", "sellers", "order_items", "order_payments")


class WarehouseBuildResult(BaseModel):
    database_path: str
    table_counts: dict[str, int]
    reference_checks: dict[str, bool]


def build_warehouse(raw_directory: Path, database_path: Path) -> WarehouseBuildResult:
    """Publish a complete static snapshot without overwriting an existing file.

    Same-filesystem hard-link publication is atomic and refuses an existing path,
    including one created during the build. Temporary artifacts are cleaned on
    failure. Individual loader commands remain available for controlled reloads.
    """
    raw = raw_directory.resolve()
    target = database_path.absolute()
    if target.exists() or target.is_symlink():
        raise FileExistsError("Target already exists; choose a new database path.")
    if target.resolve().is_relative_to(raw):
        raise ValueError("Database target must be outside the source directory.")
    for table in TABLES:
        if not (raw / f"olist_{table}_dataset.csv").is_file():
            raise FileNotFoundError(f"Missing source: olist_{table}_dataset.csv")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".warehouse-build-", dir=target.parent) as directory:
        candidate = Path(directory) / "warehouse.duckdb"
        load_customers(raw / "olist_customers_dataset.csv", candidate)
        load_orders(raw / "olist_orders_dataset.csv", candidate)
        for table in ("products", "sellers", "order_items"):
            load_commerce(table, raw / f"olist_{table}_dataset.csv", candidate)
        load_payments(raw / "olist_order_payments_dataset.csv", candidate)
        with duckdb.connect(str(candidate), read_only=True) as connection:
            checks = validate_warehouse_references(connection)
            counts = {
                table: connection.execute(
                    f"SELECT COUNT(*) FROM staging.{table}"
                ).fetchone()[0]
                for table in TABLES
            }
        if not all(checks.values()):
            raise ValueError("Reference checks incomplete; warehouse not published.")
        os.link(candidate, target)
    return WarehouseBuildResult(
        database_path=str(database_path), table_counts=counts, reference_checks=checks
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-directory", type=Path, default=Path("data/raw"))
    parser.add_argument("--database", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = build_warehouse(args.raw_directory, args.database)
    except (OSError, ValueError, csv.Error, duckdb.Error) as error:
        parser.exit(2, f"error: {error}\n")
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()

"""Load products, sellers, and items using fixed contracts and atomic snapshots."""

import argparse
import csv
from importlib.resources import files
from pathlib import Path

import duckdb
from pydantic import BaseModel

from ai_business_analyst.data.commerce_schema import (
    SPECS,
    TIMESTAMP_FORMAT,
    get_commerce_spec,
    validate_commerce_columns,
)
from ai_business_analyst.data.csv_ingestion import (
    read_normalized_csv,
    resolve_ingestion_paths,
)
from ai_business_analyst.data.numeric_contracts import INTEGER_PATTERN, MONEY_PATTERN
from ai_business_analyst.data.relationships import validate_warehouse_references


class CommerceLoadResult(BaseModel):
    source_file: str
    database_path: str
    table_name: str
    row_count: int
    reference_checks: dict[str, bool]


def load_commerce(
    table: str, csv_path: Path, database_path: Path
) -> CommerceLoadResult:
    """Replace one allowlisted snapshot, rejecting precision loss and orphan items."""
    spec = get_commerce_spec(table)
    with csv_path.open(encoding="utf-8-sig", newline="") as source:
        columns = validate_commerce_columns(
            table, next(csv.reader(source, strict=True), None)
        )
    source_path, target_path = resolve_ingestion_paths(csv_path, database_path)
    schema = (
        files("ai_business_analyst.data")
        .joinpath("sql", "staging", f"{table}.sql")
        .read_text(encoding="utf-8")
    )
    target_path.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(target_path)) as connection:
        connection.execute("BEGIN TRANSACTION")
        try:
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema = 'staging'"
                ).fetchall()
            }
            missing = set(spec.required_parents) - tables
            if missing:
                raise ValueError(
                    f"Load required parent tables first: {', '.join(sorted(missing))}."
                )
            source = read_normalized_csv(connection, source_path, columns)
            connection.register("_commerce_input", source)
            # Materialize once so validation and conversion inspect the same rows.
            connection.execute(
                "CREATE TEMP TABLE _commerce_source AS SELECT * FROM _commerce_input"
            )
            for column in (*spec.integers, *spec.money):
                pattern = INTEGER_PATTERN if column in spec.integers else MONEY_PATTERN
                row = connection.execute(
                    f"SELECT COUNT(*) FROM _commerce_source "
                    f"WHERE {column} IS NOT NULL "
                    f"AND NOT regexp_full_match({column}, ?)",
                    [pattern],
                ).fetchone()
                assert row is not None
                if row[0]:
                    raise ValueError(
                        f"Invalid numeric format in {column}: {row[0]} rows; "
                        "load not committed."
                    )
            expressions = []
            parameters = []
            for column in spec.columns:
                if column in spec.integers:
                    expressions.append(f"CAST({column} AS INTEGER)")
                elif column in spec.money:
                    expressions.append(f"CAST({column} AS DECIMAL(18, 2))")
                elif column in spec.timestamps:
                    expressions.append(f"strptime({column}, ?)")
                    parameters.append(TIMESTAMP_FORMAT)
                else:
                    expressions.append(column)
            connection.execute(schema)
            connection.execute(
                f"INSERT INTO staging.{table} ({', '.join(spec.columns)}) "
                f"SELECT {', '.join(expressions)} FROM _commerce_source",
                parameters,
            )
            row = connection.execute(f"SELECT COUNT(*) FROM staging.{table}").fetchone()
            assert row is not None
            if row[0] == 0:
                raise ValueError("Source has no data records; snapshot not replaced.")
            checks = validate_warehouse_references(connection)
            result = CommerceLoadResult(
                source_file=csv_path.name,
                database_path=str(database_path),
                table_name=f"staging.{table}",
                row_count=row[0],
                reference_checks=checks,
            )
            connection.execute("COMMIT")
        except Exception:
            connection.execute("ROLLBACK")
            raise
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table", choices=SPECS)
    parser.add_argument("csv_path", type=Path)
    parser.add_argument(
        "--database",
        type=Path,
        default=Path("data/warehouse/ai_business_analyst.duckdb"),
    )
    arguments = parser.parse_args()
    try:
        result = load_commerce(arguments.table, arguments.csv_path, arguments.database)
    except (OSError, ValueError, csv.Error, duckdb.Error) as error:
        parser.exit(2, f"error: {error}\n")
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()

"""Exercise customer types, source checks, and rollback in temporary databases."""

import csv
import json
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

from ai_business_analyst.data.load_customers import load_customers

FIXTURE = Path(__file__).parents[1] / "fixtures" / "customers_small.csv"


def _fixture_rows() -> list[dict[str, str]]:
    with FIXTURE.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def _write_csv(
    path: Path,
    rows: list[dict[str, str]],
    *,
    columns: list[str] | None = None,
    encoding: str = "utf-8",
) -> Path:
    if columns is None:
        columns = FIXTURE.read_text(encoding="utf-8").splitlines()[0].split(",")
    with path.open("w", encoding=encoding, newline="") as target:
        writer = csv.DictWriter(target, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    return path


def _stored_rows(database_path: Path) -> list[tuple]:
    with duckdb.connect(str(database_path), read_only=True) as connection:
        return connection.execute(
            "SELECT * FROM staging.customers ORDER BY customer_id"
        ).fetchall()


def test_loads_text_preserves_zeroes_and_allows_repeated_logical_identifiers(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "nested" / "warehouse.duckdb"
    original = FIXTURE.read_bytes()

    result = load_customers(FIXTURE, database_path)

    assert result.row_count == 3
    assert result.table_name == "staging.customers"
    assert result.order_references_checked is False
    rows = _stored_rows(database_path)
    assert rows[0] == ("customer-001", "logical-001", "01234", "São Paulo", "SP")
    assert rows[0][1] == rows[1][1]
    with duckdb.connect(str(database_path), read_only=True) as connection:
        schema = connection.execute("DESCRIBE staging.customers").fetchall()
    assert [column[1] for column in schema] == ["VARCHAR"] * 5
    assert [column[2] for column in schema] == ["NO"] * 5
    assert schema[0][3] == "PRI"
    assert FIXTURE.read_bytes() == original


def test_repeated_load_is_idempotent_and_changed_source_replaces_snapshot(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_customers(FIXTURE, database_path)
    initial = _stored_rows(database_path)

    load_customers(FIXTURE, database_path)

    assert _stored_rows(database_path) == initial
    rows = _fixture_rows()[:1]
    rows[0]["customer_id"] = "customer-004"
    changed = _write_csv(tmp_path / "changed.csv", rows)

    result = load_customers(changed, database_path)

    assert result.row_count == 1
    assert [row[0] for row in _stored_rows(database_path)] == ["customer-004"]


def test_duplicate_customer_ids_restore_the_previous_snapshot(tmp_path: Path) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_customers(FIXTURE, database_path)
    initial = _stored_rows(database_path)
    rows = _fixture_rows()
    rows[0]["customer_city"] = "changed-city"
    rows[1]["customer_id"] = rows[0]["customer_id"]
    invalid = _write_csv(tmp_path / "duplicate.csv", rows)

    with pytest.raises(duckdb.ConstraintException):
        load_customers(invalid, database_path)

    assert _stored_rows(database_path) == initial


@pytest.mark.parametrize(
    "column",
    [
        "customer_id",
        "customer_unique_id",
        "customer_zip_code_prefix",
        "customer_city",
        "customer_state",
    ],
)
@pytest.mark.parametrize("blank", ["", " \t\u00a0 "])
def test_missing_required_values_restore_the_previous_snapshot(
    tmp_path: Path, column: str, blank: str
) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_customers(FIXTURE, database_path)
    initial = _stored_rows(database_path)
    rows = _fixture_rows()
    rows[0][column] = blank
    invalid = _write_csv(tmp_path / "blank.csv", rows)

    with pytest.raises(duckdb.ConstraintException):
        load_customers(invalid, database_path)

    assert _stored_rows(database_path) == initial


@pytest.mark.parametrize(
    "prefix", ["1234", "123456", "12a45", "１２３４５", " 01234", "01234 "]
)
def test_invalid_postal_formats_restore_the_previous_snapshot(
    tmp_path: Path, prefix: str
) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_customers(FIXTURE, database_path)
    initial = _stored_rows(database_path)
    rows = _fixture_rows()
    rows[0]["customer_zip_code_prefix"] = prefix
    invalid = _write_csv(tmp_path / "invalid-prefix.csv", rows)

    with pytest.raises(duckdb.ConstraintException):
        load_customers(invalid, database_path)

    assert _stored_rows(database_path) == initial


def test_preserves_unrelated_tables(tmp_path: Path) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_customers(FIXTURE, database_path)
    with duckdb.connect(str(database_path)) as connection:
        connection.execute("CREATE TABLE main.marker AS SELECT 42 AS value")
        connection.execute("CREATE TABLE staging.notes AS SELECT 'keep' AS value")

    load_customers(FIXTURE, database_path)

    with duckdb.connect(str(database_path), read_only=True) as connection:
        assert connection.execute("SELECT value FROM main.marker").fetchone() == (42,)
        assert connection.execute("SELECT value FROM staging.notes").fetchone() == (
            "keep",
        )


def test_handles_reordered_headers_bom_and_quoted_source_path(tmp_path: Path) -> None:
    rows = _fixture_rows()
    source = _write_csv(
        tmp_path / "customers'input.csv",
        rows,
        columns=list(reversed(list(rows[0]))),
        encoding="utf-8-sig",
    )
    database_path = tmp_path / "warehouse.duckdb"

    load_customers(source, database_path)

    assert _stored_rows(database_path)[0] == (
        "customer-001",
        "logical-001",
        "01234",
        "São Paulo",
        "SP",
    )


def test_bad_header_does_not_replace_existing_data(tmp_path: Path) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_customers(FIXTURE, database_path)
    initial = _stored_rows(database_path)
    source = tmp_path / "bad-header.csv"
    source.write_text(
        FIXTURE.read_text(encoding="utf-8").replace("customer_state", "unexpected", 1),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="five columns once"):
        load_customers(source, database_path)

    assert _stored_rows(database_path) == initial


@pytest.mark.parametrize("field_count", [4, 6])
def test_malformed_records_restore_existing_data(
    tmp_path: Path, field_count: int
) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_customers(FIXTURE, database_path)
    initial = _stored_rows(database_path)
    source = tmp_path / "bad-record.csv"
    header = FIXTURE.read_text(encoding="utf-8").splitlines()[0]
    source.write_text(
        header + "\n" + ",".join(["value"] * field_count) + "\n", encoding="utf-8"
    )

    with pytest.raises(duckdb.Error):
        load_customers(source, database_path)

    assert _stored_rows(database_path) == initial


def test_empty_snapshot_does_not_erase_existing_data(tmp_path: Path) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_customers(FIXTURE, database_path)
    initial = _stored_rows(database_path)
    source = _write_csv(tmp_path / "empty.csv", [])

    with pytest.raises(ValueError, match="no data records"):
        load_customers(source, database_path)

    assert _stored_rows(database_path) == initial


def test_source_and_database_cannot_be_the_same_file(tmp_path: Path) -> None:
    source = tmp_path / "customers.csv"
    original = FIXTURE.read_bytes()
    source.write_bytes(original)

    with pytest.raises(ValueError, match="different files"):
        load_customers(source, source)

    assert source.read_bytes() == original


def test_command_loads_outside_the_repository(tmp_path: Path) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "ai_business_analyst.data.load_customers",
            str(FIXTURE),
            "--database",
            str(database_path),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )

    result = json.loads(completed.stdout)
    assert result["row_count"] == 3
    assert result["table_name"] == "staging.customers"
    assert result["order_references_checked"] is False
    assert "customer-001" not in completed.stdout
    assert len(_stored_rows(database_path)) == 3

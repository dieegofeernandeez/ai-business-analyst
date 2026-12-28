"""Verify real DuckDB transactions and types using only synthetic CSV inputs."""

import csv
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import duckdb
import pytest

from ai_business_analyst.data.load_orders import load_orders

FIXTURE = Path(__file__).parents[1] / "fixtures" / "orders_small.csv"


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
        columns = FIXTURE.read_text().splitlines()[0].split(",")
    with path.open("w", encoding=encoding, newline="") as target:
        writer = csv.DictWriter(target, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    return path


def _stored_rows(database_path: Path) -> list[tuple]:
    with duckdb.connect(str(database_path), read_only=True) as connection:
        return connection.execute(
            "SELECT * FROM staging.orders ORDER BY order_id"
        ).fetchall()


def test_loads_explicit_types_null_dates_and_string_identifiers(tmp_path: Path) -> None:
    database_path = tmp_path / "nested" / "warehouse.duckdb"
    original = FIXTURE.read_bytes()

    result = load_orders(FIXTURE, database_path)

    assert result.row_count == 2
    assert result.table_name == "staging.orders"
    rows = _stored_rows(database_path)
    assert rows[0][:3] == ("0001", "customer-001", "delivered")
    assert rows[0][3] == datetime(2018, 1, 1, 10)
    assert rows[1][4:7] == (None, None, None)
    with duckdb.connect(str(database_path), read_only=True) as connection:
        schema = connection.execute("DESCRIBE staging.orders").fetchall()
    assert [column[1] for column in schema] == ["VARCHAR"] * 3 + ["TIMESTAMP"] * 5
    assert schema[0][3] == "PRI"
    assert FIXTURE.read_bytes() == original


def test_repeated_load_is_idempotent_and_changed_source_replaces_snapshot(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_orders(FIXTURE, database_path)
    initial = _stored_rows(database_path)

    load_orders(FIXTURE, database_path)

    assert _stored_rows(database_path) == initial
    rows = _fixture_rows()[:1]
    rows[0]["order_id"] = "0003"
    changed = _write_csv(tmp_path / "changed.csv", rows)

    result = load_orders(changed, database_path)

    assert result.row_count == 1
    assert [row[0] for row in _stored_rows(database_path)] == ["0003"]


def test_retains_unrelated_database_objects(tmp_path: Path) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_orders(FIXTURE, database_path)
    with duckdb.connect(str(database_path)) as connection:
        connection.execute("CREATE TABLE main.marker AS SELECT 42 AS value")
        connection.execute("CREATE TABLE staging.notes AS SELECT 'keep' AS value")

    load_orders(FIXTURE, database_path)

    with duckdb.connect(str(database_path), read_only=True) as connection:
        assert connection.execute("SELECT value FROM main.marker").fetchone() == (42,)
        assert connection.execute("SELECT value FROM staging.notes").fetchone() == (
            "keep",
        )


def test_duplicate_keys_roll_back_the_previous_snapshot(tmp_path: Path) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_orders(FIXTURE, database_path)
    initial = _stored_rows(database_path)
    rows = _fixture_rows()
    rows[0]["customer_id"] = "changed-customer"
    rows[1]["order_id"] = rows[0]["order_id"]
    invalid = _write_csv(tmp_path / "duplicates.csv", rows)

    with pytest.raises(duckdb.ConstraintException):
        load_orders(invalid, database_path)

    assert _stored_rows(database_path) == initial


@pytest.mark.parametrize(
    "column",
    [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ],
)
def test_invalid_dates_fail_and_restore_previous_snapshot(
    tmp_path: Path, column: str
) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_orders(FIXTURE, database_path)
    initial = _stored_rows(database_path)
    rows = _fixture_rows()
    rows[0][column] = "not-a-date"
    invalid = _write_csv(tmp_path / "invalid-date.csv", rows)

    with pytest.raises(duckdb.Error):
        load_orders(invalid, database_path)

    assert _stored_rows(database_path) == initial


@pytest.mark.parametrize(
    "column",
    [
        "order_id",
        "customer_id",
        "order_status",
        "order_purchase_timestamp",
        "order_estimated_delivery_date",
    ],
)
@pytest.mark.parametrize("blank", ["", " \t\u00a0 "])
def test_missing_required_values_roll_back_the_previous_snapshot(
    tmp_path: Path, column: str, blank: str
) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_orders(FIXTURE, database_path)
    initial = _stored_rows(database_path)
    rows = _fixture_rows()
    rows[0][column] = blank
    invalid = _write_csv(tmp_path / "missing-value.csv", rows)

    with pytest.raises(duckdb.ConstraintException):
        load_orders(invalid, database_path)

    assert _stored_rows(database_path) == initial


def test_preserves_optional_blanks_source_anomalies_and_unknown_statuses(
    tmp_path: Path,
) -> None:
    rows = _fixture_rows()
    rows[0]["order_approved_at"] = "2017-12-31 10:00:00"
    rows[0]["order_delivered_carrier_date"] = "2017-12-31 12:00:00"
    rows[0]["order_delivered_customer_date"] = "2017-12-30 10:00:00"
    rows[1]["order_status"] = "new-source-status"
    rows[1]["order_approved_at"] = " \t\u00a0 "
    source = _write_csv(tmp_path / "anomalies.csv", rows)
    database_path = tmp_path / "warehouse.duckdb"

    load_orders(source, database_path)

    stored = _stored_rows(database_path)
    assert stored[0][4] < stored[0][3]
    assert stored[0][6] < stored[0][5]
    assert stored[1][2] == "new-source-status"
    assert stored[1][4:7] == (None, None, None)


def test_handles_reordered_headers_bom_and_a_quote_in_the_source_path(
    tmp_path: Path,
) -> None:
    rows = _fixture_rows()
    source = _write_csv(
        tmp_path / "orders'input.csv",
        rows,
        columns=list(reversed(list(rows[0]))),
        encoding="utf-8-sig",
    )
    database_path = tmp_path / "warehouse.duckdb"

    load_orders(source, database_path)

    assert _stored_rows(database_path)[0][:3] == ("0001", "customer-001", "delivered")


def test_rejects_unknown_headers_without_replacing_existing_data(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_orders(FIXTURE, database_path)
    initial = _stored_rows(database_path)
    source = tmp_path / "bad-header.csv"
    source.write_text(FIXTURE.read_text().replace("order_status", "unknown_column", 1))

    with pytest.raises(ValueError, match="eight columns once"):
        load_orders(source, database_path)

    assert _stored_rows(database_path) == initial


@pytest.mark.parametrize("field_count", [7, 9])
def test_malformed_records_roll_back_existing_data(
    tmp_path: Path, field_count: int
) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_orders(FIXTURE, database_path)
    initial = _stored_rows(database_path)
    source = tmp_path / "bad-width.csv"
    header = FIXTURE.read_text().splitlines()[0]
    source.write_text(header + "\n" + ",".join(["value"] * field_count) + "\n")

    with pytest.raises(duckdb.Error):
        load_orders(source, database_path)

    assert _stored_rows(database_path) == initial


def test_empty_snapshot_does_not_erase_existing_data(tmp_path: Path) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_orders(FIXTURE, database_path)
    initial = _stored_rows(database_path)
    empty = _write_csv(tmp_path / "empty.csv", [])

    with pytest.raises(ValueError, match="no data records"):
        load_orders(empty, database_path)

    assert _stored_rows(database_path) == initial


def test_source_and_database_cannot_be_the_same_file(tmp_path: Path) -> None:
    source = tmp_path / "orders.csv"
    original = FIXTURE.read_bytes()
    source.write_bytes(original)

    with pytest.raises(ValueError, match="different files"):
        load_orders(source, source)

    assert source.read_bytes() == original


def test_command_loads_from_outside_the_repository(tmp_path: Path) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "ai_business_analyst.data.load_orders",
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
    assert result["row_count"] == 2
    assert result["table_name"] == "staging.orders"
    assert "customer-001" not in completed.stdout
    assert len(_stored_rows(database_path)) == 2

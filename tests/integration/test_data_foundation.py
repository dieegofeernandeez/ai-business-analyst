"""Exercise the complete foundation using hand-calculated synthetic sources."""

import csv
import hashlib
import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import duckdb
import pytest
from pydantic import TypeAdapter

from ai_business_analyst.analysis.metrics import monthly_delivered_item_value
from ai_business_analyst.analysis.reconciliation import (
    order_financials,
    reconciliation_summary,
)
from ai_business_analyst.analysis.reference_questions import (
    ReferenceAnswer,
    reference_answers,
    verify_reference_answers,
)
from ai_business_analyst.data.build_warehouse import TABLES, build_warehouse
from ai_business_analyst.data.load_orders import load_orders
from ai_business_analyst.data.load_payments import load_payments


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def _write(
    path: Path,
    rows: list[dict[str, str]],
    columns: list[str] | None = None,
    encoding: str = "utf-8",
) -> Path:
    with path.open("w", encoding=encoding, newline="") as target:
        writer = csv.DictWriter(target, fieldnames=columns or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


def _snapshot(database: Path) -> dict[str, list[tuple]]:
    with duckdb.connect(str(database), read_only=True) as con:
        return {
            table: con.execute(f"SELECT * FROM staging.{table} ORDER BY ALL").fetchall()
            for table in TABLES
        }


def test_build_and_repeat_load_preserve_exact_six_table_snapshot(
    foundation_database: Path, foundation_sources: Path
) -> None:
    before = _snapshot(foundation_database)
    result = load_payments(
        foundation_sources / "olist_order_payments_dataset.csv", foundation_database
    )
    assert result.row_count == 5
    assert len(result.reference_checks) == 5 and all(result.reference_checks.values())
    assert _snapshot(foundation_database) == before
    assert before["order_payments"][2][-2:] == (0, Decimal("0.00"))
    with duckdb.connect(str(foundation_database), read_only=True) as con:
        schema = con.execute("DESCRIBE staging.order_payments").fetchall()
    assert schema[0][3] == schema[1][3] == "PRI"
    assert schema[-1][1] == "DECIMAL(18,2)"


@pytest.mark.parametrize(
    "column,value",
    [
        ("payment_sequential", "0"),
        ("payment_sequential", "1.5"),
        ("payment_sequential", "2147483648"),
        ("payment_installments", "-1"),
        ("payment_installments", "1.5"),
        ("payment_value", "0.105"),
        ("payment_value", "10000000000000000.00"),
        ("payment_value", "NaN"),
        ("payment_value", "-1"),
        ("order_id", "unknown-order"),
    ],
)
def test_bad_payments_roll_back_all_tables(
    foundation_database: Path,
    foundation_sources: Path,
    tmp_path: Path,
    column: str,
    value: str,
) -> None:
    before = _snapshot(foundation_database)
    rows = _rows(foundation_sources / "olist_order_payments_dataset.csv")
    rows[0][column] = value
    source = _write(tmp_path / "bad.csv", rows)
    with pytest.raises((ValueError, duckdb.Error)):
        load_payments(source, foundation_database)
    assert _snapshot(foundation_database) == before


@pytest.mark.parametrize(
    "column",
    [
        "order_id",
        "payment_sequential",
        "payment_type",
        "payment_installments",
        "payment_value",
    ],
)
def test_required_payment_fields_reject_unicode_blanks(
    foundation_database: Path, foundation_sources: Path, tmp_path: Path, column: str
) -> None:
    before = _snapshot(foundation_database)
    rows = _rows(foundation_sources / "olist_order_payments_dataset.csv")
    rows[0][column] = " \t\u00a0 "
    with pytest.raises(duckdb.ConstraintException):
        load_payments(_write(tmp_path / "blank.csv", rows), foundation_database)
    assert _snapshot(foundation_database) == before


def test_duplicate_typed_key_rolls_back(
    foundation_database: Path, foundation_sources: Path, tmp_path: Path
) -> None:
    before = _snapshot(foundation_database)
    rows = _rows(foundation_sources / "olist_order_payments_dataset.csv")
    rows[1]["payment_sequential"] = "01.0"
    with pytest.raises(duckdb.ConstraintException):
        load_payments(_write(tmp_path / "duplicate.csv", rows), foundation_database)
    assert _snapshot(foundation_database) == before


def test_orders_reload_cannot_orphan_payment_only_parent(
    foundation_database: Path, foundation_sources: Path, tmp_path: Path
) -> None:
    before = _snapshot(foundation_database)
    rows = [
        row
        for row in _rows(foundation_sources / "olist_orders_dataset.csv")
        if row["order_id"] != "0003"
    ]
    with pytest.raises(ValueError, match="Payments with no matching order"):
        load_orders(_write(tmp_path / "parent.csv", rows), foundation_database)
    assert _snapshot(foundation_database) == before


@pytest.mark.parametrize("bad_source", ["header_only", "wrong_width", "wrong_header"])
def test_invalid_payment_structure_preserves_snapshots(
    foundation_database: Path, foundation_sources: Path, tmp_path: Path, bad_source: str
) -> None:
    before = _snapshot(foundation_database)
    header = (
        (foundation_sources / "olist_order_payments_dataset.csv")
        .read_text()
        .splitlines()[0]
    )
    path = tmp_path / "bad.csv"
    path.write_text(
        "unknown\n"
        if bad_source == "wrong_header"
        else header + ("\n" if bad_source == "header_only" else "\nvalue\n")
    )
    with pytest.raises((ValueError, duckdb.Error)):
        load_payments(path, foundation_database)
    assert _snapshot(foundation_database) == before


def test_reordered_bom_and_quoted_path_retain_values(
    foundation_database: Path, foundation_sources: Path, tmp_path: Path
) -> None:
    before = _snapshot(foundation_database)
    rows = _rows(foundation_sources / "olist_order_payments_dataset.csv")
    path = _write(
        tmp_path / "source'file.csv", rows, list(reversed(list(rows[0]))), "utf-8-sig"
    )
    load_payments(path, foundation_database)
    assert _snapshot(foundation_database) == before


def test_payment_parent_required_and_source_path_protected(
    foundation_sources: Path, tmp_path: Path
) -> None:
    source = foundation_sources / "olist_order_payments_dataset.csv"
    before = source.read_bytes()
    with pytest.raises(ValueError, match="different files"):
        load_payments(source, source)
    assert source.read_bytes() == before
    with pytest.raises(ValueError, match="parent table orders"):
        load_payments(source, tmp_path / "no-orders.duckdb")


def test_new_payment_labels_are_preserved(
    foundation_database: Path, foundation_sources: Path, tmp_path: Path
) -> None:
    rows = _rows(foundation_sources / "olist_order_payments_dataset.csv")
    rows[0]["payment_type"] = "future_méthod "
    load_payments(_write(tmp_path / "labels.csv", rows), foundation_database)
    assert _snapshot(foundation_database)["order_payments"][0][2] == "future_méthod "


def test_builder_counts_and_refuses_existing_or_source_target(
    foundation_sources: Path, tmp_path: Path
) -> None:
    target = tmp_path / "rebuilt.duckdb"
    result = build_warehouse(foundation_sources, target)
    assert result.table_counts == dict(
        customers=3, orders=6, products=2, sellers=2, order_items=5, order_payments=5
    )
    assert all(result.reference_checks.values())
    before = target.read_bytes()
    with pytest.raises(FileExistsError):
        build_warehouse(foundation_sources, target)
    assert target.read_bytes() == before
    with pytest.raises(ValueError, match="outside"):
        build_warehouse(foundation_sources, foundation_sources / "database.duckdb")


@pytest.mark.parametrize("failure", ["missing", "orphan"])
def test_builder_never_publishes_partial_warehouse(
    foundation_sources: Path, tmp_path: Path, failure: str
) -> None:
    source = foundation_sources / "olist_order_payments_dataset.csv"
    if failure == "missing":
        source.unlink()
    else:
        rows = _rows(source)
        rows[0]["order_id"] = "orphan"
        _write(source, rows)
    target = tmp_path / "never-published.duckdb"
    with pytest.raises((OSError, ValueError)):
        build_warehouse(foundation_sources, target)
    assert not target.exists()
    assert not list(tmp_path.glob(".warehouse-build-*"))


def test_order_aggregation_avoids_fanout_and_preserves_every_missing_case(
    foundation_database: Path,
) -> None:
    before = hashlib.sha256(foundation_database.read_bytes()).hexdigest()
    rows = {row.order_id: row for row in order_financials(foundation_database)}
    assert len(rows) == 6
    first = rows["0001"]
    assert (first.item_count, first.payment_record_count) == (2, 2)
    assert (first.item_value, first.freight_value, first.payment_value) == (
        Decimal("0.30"),
        Decimal("3.00"),
        Decimal("3.30"),
    )
    assert first.payment_minus_items_and_freight == Decimal("0.00")
    assert first.comparison_status == "matched"
    assert rows["0002"].payment_value == Decimal("0.00")
    assert rows["0002"].comparison_status == "different"
    assert rows["0003"].comparison_status == "missing_items"
    assert (
        rows["0003"].item_value is rows["0003"].payment_minus_items_and_freight is None
    )
    assert rows["0004"].comparison_status == "missing_payments"
    assert rows["0004"].payment_value is None
    assert rows["0005"].comparison_status == "missing_items_and_payments"
    assert rows["0005"].item_value is rows["0005"].payment_value is None
    assert rows["0006"].payment_minus_items_and_freight == Decimal("0.01")
    assert rows["0006"].comparison_status == "different"
    summary = {
        row.comparison_status: row
        for row in reconciliation_summary(foundation_database)
    }
    assert summary["different"].order_count == 2
    assert sum(row.order_count for row in summary.values()) == 6
    assert summary["missing_payments"].payment_value is None
    assert monthly_delivered_item_value(foundation_database)[0].item_value == Decimal(
        "6.30"
    )
    assert hashlib.sha256(foundation_database.read_bytes()).hexdigest() == before


def test_reference_answers_are_hand_calculated_and_tampering_is_detected(
    foundation_database: Path, tmp_path: Path
) -> None:
    answers = reference_answers(foundation_database)
    by_id = {answer.definition.id: answer for answer in answers}
    assert len(answers) == 6
    assert by_id["orders_by_status"].rows == [
        {"order_status": "canceled", "order_count": 1},
        {"order_status": "delivered", "order_count": 5},
    ]
    assert by_id["monthly_delivered_item_value"].rows == [
        {
            "purchase_month": "2018-01-01",
            "order_count": 3,
            "item_count": 4,
            "item_value": "6.30",
        }
    ]
    assert by_id["payments_by_type"].rows == [
        {
            "payment_type": "credit_card",
            "payment_record_count": 3,
            "order_count": 3,
            "payment_value": "12.11",
        },
        {
            "payment_type": "not_defined",
            "payment_record_count": 1,
            "order_count": 1,
            "payment_value": "0.00",
        },
        {
            "payment_type": "voucher",
            "payment_record_count": 1,
            "order_count": 1,
            "payment_value": "2.20",
        },
    ]
    assert by_id["orders_without_payments"].rows == [
        {"order_status": "delivered", "order_count": 2}
    ]
    assert by_id["net_profit"].definition.outcome == "insufficient_data"
    assert by_id["net_profit"].definition.sql_resource is None
    assert by_id["net_profit"].rows == []
    expected = tmp_path / "expected.json"
    expected.write_bytes(TypeAdapter(list[ReferenceAnswer]).dump_json(answers))
    verify_reference_answers(foundation_database, expected)
    changed = json.loads(expected.read_text())
    changed[0]["rows"][0]["order_count"] = 999
    expected.write_text(json.dumps(changed))
    with pytest.raises(ValueError, match="differ"):
        verify_reference_answers(foundation_database, expected)


def test_commands_run_outside_repo(
    foundation_database: Path, foundation_sources: Path, tmp_path: Path
) -> None:
    def run(module: str, *args: str) -> dict | list:
        result = subprocess.run(
            [sys.executable, "-m", "ai_business_analyst." + module, *args],
            cwd=tmp_path,
            check=True,
            capture_output=True,
            text=True,
        )
        return json.loads(result.stdout)

    assert (
        run(
            "data.load_payments",
            str(foundation_sources / "olist_order_payments_dataset.csv"),
            "--database",
            str(foundation_database),
        )["row_count"]
        == 5
    )
    assert (
        len(run("analysis.reconciliation", "--database", str(foundation_database))) == 5
    )
    assert (
        len(run("analysis.reference_questions", "--database", str(foundation_database)))
        == 6
    )
    assert (
        run(
            "data.build_warehouse",
            "--raw-directory",
            str(foundation_sources),
            "--database",
            str(tmp_path / "cli.duckdb"),
        )["table_counts"]["orders"]
        == 6
    )


def test_builder_publication_race_preserves_competing_file(
    foundation_sources: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import os

    original_link = os.link
    target = tmp_path / "race.duckdb"

    def competing_publish(source: Path, destination: Path) -> None:
        Path(destination).write_bytes(b"other writer")
        original_link(source, destination)

    monkeypatch.setattr(
        "ai_business_analyst.data.build_warehouse.os.link", competing_publish
    )
    with pytest.raises(FileExistsError):
        build_warehouse(foundation_sources, target)
    assert target.read_bytes() == b"other writer"
    assert not list(tmp_path.glob(".warehouse-build-*"))

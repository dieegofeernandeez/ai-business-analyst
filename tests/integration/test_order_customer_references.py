"""Check both snapshot replacement paths before committing cross-table changes."""

import csv
from pathlib import Path

import duckdb
import pytest

from ai_business_analyst.data.load_customers import load_customers
from ai_business_analyst.data.load_orders import load_orders

FIXTURE_DIRECTORY = Path(__file__).parents[1] / "fixtures"
CUSTOMERS = FIXTURE_DIRECTORY / "customers_small.csv"
ORDERS = FIXTURE_DIRECTORY / "orders_small.csv"


def _read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def _write_rows(path: Path, rows: list[dict[str, str]]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


def _snapshots(database_path: Path) -> tuple[list[tuple], list[tuple]]:
    with duckdb.connect(str(database_path), read_only=True) as connection:
        orders = connection.execute(
            "SELECT * FROM staging.orders ORDER BY order_id"
        ).fetchall()
        customers = connection.execute(
            "SELECT * FROM staging.customers ORDER BY customer_id"
        ).fetchall()
    return orders, customers


def test_orders_first_defers_then_customers_checks_references(tmp_path: Path) -> None:
    database_path = tmp_path / "warehouse.duckdb"

    orders_result = load_orders(ORDERS, database_path)
    customers_result = load_customers(CUSTOMERS, database_path)

    assert orders_result.customer_references_checked is False
    assert customers_result.order_references_checked is True
    with duckdb.connect(str(database_path), read_only=True) as connection:
        counts = dict(
            connection.execute("""
            SELECT customers.customer_state, COUNT(*)
            FROM staging.orders AS orders
            JOIN staging.customers AS customers
                ON orders.customer_id = customers.customer_id
            GROUP BY customers.customer_state
        """).fetchall()
        )
    assert counts == {"SP": 1, "PE": 1}


def test_customers_first_defers_then_orders_checks_references(tmp_path: Path) -> None:
    database_path = tmp_path / "warehouse.duckdb"

    customers_result = load_customers(CUSTOMERS, database_path)
    orders_result = load_orders(ORDERS, database_path)

    assert customers_result.order_references_checked is False
    assert orders_result.customer_references_checked is True


def test_removing_a_referenced_customer_rolls_back_both_snapshots(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_orders(ORDERS, database_path)
    load_customers(CUSTOMERS, database_path)
    initial = _snapshots(database_path)
    rows = [
        row for row in _read_rows(CUSTOMERS) if row["customer_id"] != "customer-002"
    ]
    source = _write_rows(tmp_path / "missing-customer.csv", rows)

    with pytest.raises(ValueError, match="Orders with no matching customer: 1"):
        load_customers(source, database_path)

    assert _snapshots(database_path) == initial


def test_unknown_customer_in_order_reload_restores_both_snapshots(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_customers(CUSTOMERS, database_path)
    load_orders(ORDERS, database_path)
    initial = _snapshots(database_path)
    rows = _read_rows(ORDERS)
    rows[0]["customer_id"] = "unknown-customer"
    source = _write_rows(tmp_path / "unknown-customer.csv", rows)

    with pytest.raises(ValueError, match="Orders with no matching customer: 1"):
        load_orders(source, database_path)

    assert _snapshots(database_path) == initial


def test_first_customer_snapshot_failure_keeps_orders_and_no_customer_table(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_orders(ORDERS, database_path)
    rows = _read_rows(CUSTOMERS)
    rows[0]["customer_id"] = "not-referenced"
    source = _write_rows(tmp_path / "incomplete.csv", rows)

    with pytest.raises(ValueError, match="no matching customer"):
        load_customers(source, database_path)

    with duckdb.connect(str(database_path), read_only=True) as connection:
        assert connection.execute("SELECT COUNT(*) FROM staging.orders").fetchone() == (
            2,
        )
        assert connection.execute("""
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_schema = 'staging' AND table_name = 'customers'
        """).fetchone() == (0,)


def test_first_orders_snapshot_failure_keeps_customers_and_no_orders_table(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_customers(CUSTOMERS, database_path)
    rows = _read_rows(ORDERS)
    rows[0]["customer_id"] = "unknown-customer"
    source = _write_rows(tmp_path / "unknown-customer.csv", rows)

    with pytest.raises(ValueError, match="no matching customer"):
        load_orders(source, database_path)

    with duckdb.connect(str(database_path), read_only=True) as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM staging.customers"
        ).fetchone() == (3,)
        assert connection.execute("""
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_schema = 'staging' AND table_name = 'orders'
        """).fetchone() == (0,)


def test_reloading_either_table_retains_the_valid_join(tmp_path: Path) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_customers(CUSTOMERS, database_path)
    load_orders(ORDERS, database_path)
    initial = _snapshots(database_path)

    customers_result = load_customers(CUSTOMERS, database_path)
    orders_result = load_orders(ORDERS, database_path)

    assert customers_result.order_references_checked is True
    assert orders_result.customer_references_checked is True
    assert _snapshots(database_path) == initial


def test_multiple_orders_can_reference_one_customer_record(tmp_path: Path) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_customers(CUSTOMERS, database_path)
    rows = _read_rows(ORDERS)
    rows.append({**rows[0], "order_id": "0003"})
    source = _write_rows(tmp_path / "extra-order.csv", rows)

    result = load_orders(source, database_path)

    assert result.row_count == 3
    assert result.customer_references_checked is True


def test_removing_an_unreferenced_customer_is_allowed(tmp_path: Path) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_orders(ORDERS, database_path)
    load_customers(CUSTOMERS, database_path)
    rows = _read_rows(CUSTOMERS)[:2]
    source = _write_rows(tmp_path / "referenced-customers.csv", rows)

    result = load_customers(source, database_path)

    assert result.row_count == 2
    assert result.order_references_checked is True
    assert len(_snapshots(database_path)[0]) == 2


def test_orphan_error_counts_orders_not_distinct_missing_ids(tmp_path: Path) -> None:
    database_path = tmp_path / "warehouse.duckdb"
    load_customers(CUSTOMERS, database_path)
    load_orders(ORDERS, database_path)
    initial = _snapshots(database_path)
    rows = _read_rows(ORDERS)
    for row in rows:
        row["customer_id"] = "unknown-customer"
    source = _write_rows(tmp_path / "two-orphans.csv", rows)

    with pytest.raises(
        ValueError, match="Orders with no matching customer: 2"
    ) as caught:
        load_orders(source, database_path)

    assert "unknown-customer" not in str(caught.value)
    assert _snapshots(database_path) == initial

"""Synthetic warehouse fixtures; no downloaded data or API access is required."""

from pathlib import Path

import pytest

from ai_business_analyst.data.load_commerce import load_commerce
from ai_business_analyst.data.load_customers import load_customers
from ai_business_analyst.data.load_orders import load_orders


@pytest.fixture
def commerce_database(tmp_path: Path) -> Path:
    fixtures = Path(__file__).parent / "fixtures"
    database = tmp_path / "warehouse.duckdb"
    load_customers(fixtures / "customers_small.csv", database)
    load_orders(fixtures / "orders_small.csv", database)
    for table in ("products", "sellers", "order_items"):
        load_commerce(table, fixtures / f"{table}_small.csv", database)
    return database


@pytest.fixture
def foundation_sources(tmp_path: Path) -> Path:
    """Six orders cover exact matches, cent differences, and all missing cases."""
    import csv
    import shutil

    fixtures = Path(__file__).parent / "fixtures"
    raw = tmp_path / "sources"
    raw.mkdir()
    for table in ("customers", "products", "sellers", "orders", "order_items"):
        shutil.copyfile(
            fixtures / f"{table}_small.csv", raw / f"olist_{table}_dataset.csv"
        )

    def read(table: str) -> list[dict[str, str]]:
        with (raw / f"olist_{table}_dataset.csv").open(
            newline="", encoding="utf-8"
        ) as file:
            return list(csv.DictReader(file))

    def write(table: str, rows: list[dict[str, str]]) -> None:
        with (raw / f"olist_{table}_dataset.csv").open(
            "w", newline="", encoding="utf-8"
        ) as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    orders = read("orders")
    orders.extend(
        {**orders[0], "order_id": f"{number:04}", "customer_id": "customer-003"}
        for number in range(3, 7)
    )
    write("orders", orders)
    items = read("order_items")
    items.extend(
        {**items[0], "order_id": order_id, "price": price, "freight_value": "0.00"}
        for order_id, price in [("0004", "5.00"), ("0006", "1.00")]
    )
    write("order_items", items)
    write(
        "order_payments",
        [
            dict(
                order_id=order_id,
                payment_sequential=seq,
                payment_type=method,
                payment_installments=installments,
                payment_value=amount,
            )
            for order_id, seq, method, installments, amount in [
                ("0001", "1", "credit_card", "3", "1.10"),
                ("0001", "2", "voucher", "1", "2.20"),
                ("0002", "1", "not_defined", "0", "0.00"),
                ("0003", "1", "credit_card", "12", "10.00"),
                ("0006", "1", "credit_card", "1", "1.01"),
            ]
        ],
    )
    return raw


@pytest.fixture
def foundation_database(foundation_sources: Path, tmp_path: Path) -> Path:
    from ai_business_analyst.data.build_warehouse import build_warehouse

    database = tmp_path / "foundation.duckdb"
    build_warehouse(foundation_sources, database)
    return database

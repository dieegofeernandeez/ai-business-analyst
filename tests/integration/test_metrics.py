"""Verify the first business definition with hand-calculated decimal results."""

import csv
import hashlib
import json
import subprocess
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

from ai_business_analyst.analysis.metrics import monthly_delivered_item_value
from ai_business_analyst.data.load_commerce import load_commerce
from ai_business_analyst.data.load_orders import load_orders

FIXTURES = Path(__file__).parents[1] / "fixtures"


def test_metric_excludes_canceled_orders_and_freight_and_retains_unknown_categories(
    commerce_database: Path,
) -> None:
    before = hashlib.sha256(commerce_database.read_bytes()).hexdigest()
    result = monthly_delivered_item_value(commerce_database)
    assert len(result) == 1
    assert result[0].purchase_month == date(2018, 1, 1)
    assert result[0].order_count == 1
    assert result[0].item_count == 2
    assert result[0].item_value == Decimal("0.30")
    assert hashlib.sha256(commerce_database.read_bytes()).hexdigest() == before


def test_metric_uses_purchase_month_and_returns_chronological_results(
    commerce_database: Path, tmp_path: Path
) -> None:
    def copy_with_extra(filename: str, extra: dict[str, str]) -> Path:
        with (FIXTURES / filename).open(encoding="utf-8", newline="") as source:
            rows = list(csv.DictReader(source))
        rows.append({**rows[0], **extra})
        path = tmp_path / filename
        with path.open("w", encoding="utf-8", newline="") as target:
            writer = csv.DictWriter(target, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        return path

    orders = copy_with_extra(
        "orders_small.csv",
        {"order_id": "0003", "order_purchase_timestamp": "2018-02-01 10:00:00"},
    )
    load_orders(orders, commerce_database)
    items = copy_with_extra(
        "order_items_small.csv", {"order_id": "0003", "price": "0.05"}
    )
    load_commerce("order_items", items, commerce_database)
    result = monthly_delivered_item_value(commerce_database)
    assert [row.purchase_month for row in result] == [
        date(2018, 1, 1),
        date(2018, 2, 1),
    ]
    assert [row.item_value for row in result] == [Decimal("0.30"), Decimal("0.05")]


def test_metric_cli_keeps_money_as_decimal_strings(
    commerce_database: Path, tmp_path: Path
) -> None:
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "ai_business_analyst.analysis.metrics",
            "--database",
            str(commerce_database),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )
    result = json.loads(completed.stdout)
    assert result[0]["item_value"] == "0.30"


def test_missing_delivered_items_returns_no_observations(
    commerce_database: Path, tmp_path: Path
) -> None:
    with (FIXTURES / "order_items_small.csv").open(newline="") as source:
        rows = list(csv.DictReader(source))
    # Keep only the canceled order's item. The delivered order still exists.
    path = tmp_path / "canceled-only.csv"
    with path.open("w", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerow(rows[-1])
    load_commerce("order_items", path, commerce_database)
    assert monthly_delivered_item_value(commerce_database) == []

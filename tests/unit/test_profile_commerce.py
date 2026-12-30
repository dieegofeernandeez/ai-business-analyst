"""Check formats, exact decimal summaries, and typed-key profiling."""

import csv
import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from ai_business_analyst.data.profile_commerce import profile_commerce

FIXTURES = Path(__file__).parents[1] / "fixtures"


def _changed_source(tmp_path: Path, table: str, column: str, value: str) -> Path:
    with (FIXTURES / f"{table}_small.csv").open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    rows[0][column] = value
    path = tmp_path / "changed.csv"
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


@pytest.mark.parametrize(
    "table,count", [("order_items", 3), ("products", 2), ("sellers", 2)]
)
def test_profiles_each_source_without_changing_original(table: str, count: int) -> None:
    path = FIXTURES / f"{table}_small.csv"
    original = path.read_bytes()
    result = profile_commerce(table, path)
    assert result.row_count == result.key.distinct_count == count
    assert result.key.duplicate_rows == 0
    assert path.read_bytes() == original


def test_exact_money_and_missing_product_metadata_are_reported() -> None:
    items = profile_commerce("order_items", FIXTURES / "order_items_small.csv")
    assert items.numbers["price"].total == Decimal("100.29")
    assert items.numbers["price"].minimum == Decimal("0.10")
    products = profile_commerce("products", FIXTURES / "products_small.csv")
    assert products.null_counts["product_category_name"] == 1
    assert products.numbers["product_weight_g"].valid_count == 1


@pytest.mark.parametrize(
    "table,column,value",
    [
        ("order_items", "price", "0.105"),
        ("order_items", "price", "10000000000000000.00"),
        ("order_items", "freight_value", "-0.01"),
        ("order_items", "order_item_id", "0"),
        ("order_items", "order_item_id", "1.5"),
        ("order_items", "order_item_id", "2147483648"),
        ("products", "product_weight_g", "10.5"),
        ("products", "product_name_lenght", "NaN"),
    ],
)
def test_reports_invalid_numbers_without_dropping_rows(
    tmp_path: Path, table: str, column: str, value: str
) -> None:
    path = _changed_source(tmp_path, table, column, value)
    result = profile_commerce(table, path)
    assert result.numbers[column].invalid_count == 1
    assert result.row_count == (3 if table == "order_items" else 2)


def test_composite_key_detects_equivalent_integer_representations(
    tmp_path: Path,
) -> None:
    path = _changed_source(tmp_path, "order_items", "order_item_id", "2.0")
    result = profile_commerce("order_items", path)
    assert result.key.duplicate_rows == 1


def test_reports_invalid_dates_and_postal_prefixes(tmp_path: Path) -> None:
    path = _changed_source(tmp_path, "order_items", "shipping_limit_date", "bad-date")
    assert (
        profile_commerce("order_items", path)
        .timestamps["shipping_limit_date"]
        .invalid_count
        == 1
    )
    path = _changed_source(tmp_path, "sellers", "seller_zip_code_prefix", "1234")
    assert profile_commerce("sellers", path).invalid_postal_prefixes == {
        "seller_zip_code_prefix": 1
    }


@pytest.mark.parametrize("table", ["order_items", "products", "sellers"])
def test_rejects_bad_headers_and_record_widths(tmp_path: Path, table: str) -> None:
    path = tmp_path / "bad.csv"
    path.write_text("unknown\n", encoding="utf-8")
    with pytest.raises(ValueError, match="columns once"):
        profile_commerce(table, path)
    header = (
        (FIXTURES / f"{table}_small.csv").read_text(encoding="utf-8").splitlines()[0]
    )
    path.write_text(header + "\nvalue\n", encoding="utf-8")
    with pytest.raises(ValueError, match="field count"):
        profile_commerce(table, path)


@pytest.mark.parametrize("table", ["order_items", "products", "sellers"])
def test_cli_runs_outside_repo_without_source_identifiers(
    tmp_path: Path, table: str
) -> None:
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "ai_business_analyst.data.profile_commerce",
            table,
            str(FIXTURES / f"{table}_small.csv"),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )
    result = json.loads(completed.stdout)
    assert result["row_count"] == (3 if table == "order_items" else 2)
    assert "product-001" not in completed.stdout


def test_unknown_table_is_rejected_before_reading_source(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Unknown commerce table"):
        profile_commerce("orders", tmp_path / "missing.csv")

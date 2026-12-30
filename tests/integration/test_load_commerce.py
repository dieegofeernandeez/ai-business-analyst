"""Check typed catalog/item snapshots and protect the complete reference graph."""

import csv
import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import duckdb
import pytest

from ai_business_analyst.data.load_commerce import load_commerce
from ai_business_analyst.data.load_orders import load_orders

FIXTURES = Path(__file__).parents[1] / "fixtures"
KEYS = {
    "orders": "order_id",
    "customers": "customer_id",
    "products": "product_id",
    "sellers": "seller_id",
    "order_items": "order_id, order_item_id",
}


def _rows(table: str) -> list[dict[str, str]]:
    with (FIXTURES / f"{table}_small.csv").open(encoding="utf-8", newline="") as source:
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


def _snapshots(database: Path) -> dict[str, list[tuple]]:
    with duckdb.connect(str(database), read_only=True) as connection:
        return {
            table: connection.execute(
                f"SELECT * FROM staging.{table} ORDER BY {key}"
            ).fetchall()
            for table, key in KEYS.items()
        }


def test_loads_exact_money_composite_key_and_nullable_metadata(
    commerce_database: Path,
) -> None:
    data = _snapshots(commerce_database)
    assert data["order_items"][0][1] == 1
    assert data["order_items"][0][5:] == (Decimal("0.10"), Decimal("1.00"))
    assert data["products"][1][1:] == (None,) * 8
    assert data["sellers"][0][1:3] == ("00123", "São Paulo")
    with duckdb.connect(str(commerce_database), read_only=True) as connection:
        schema = connection.execute("DESCRIBE staging.order_items").fetchall()
    assert schema[0][3] == schema[1][3] == "PRI"
    assert schema[5][1] == schema[6][1] == "DECIMAL(18,2)"


@pytest.mark.parametrize("table", ["products", "sellers", "order_items"])
def test_reloading_a_snapshot_retains_every_table(
    commerce_database: Path, table: str
) -> None:
    before = _snapshots(commerce_database)
    result = load_commerce(table, FIXTURES / f"{table}_small.csv", commerce_database)
    assert result.reference_checks.pop("payments_orders") is False
    assert all(result.reference_checks.values())
    assert _snapshots(commerce_database) == before


@pytest.mark.parametrize("table", ["orders", "products", "sellers"])
def test_parent_reload_cannot_orphan_items(
    commerce_database: Path, tmp_path: Path, table: str
) -> None:
    before = _snapshots(commerce_database)
    source = _write(tmp_path / "missing-parent.csv", _rows(table)[1:])
    with pytest.raises(ValueError, match="Items with no matching"):
        if table == "orders":
            load_orders(source, commerce_database)
        else:
            load_commerce(table, source, commerce_database)
    assert _snapshots(commerce_database) == before


@pytest.mark.parametrize("column", ["order_id", "product_id", "seller_id"])
def test_item_reload_cannot_introduce_unknown_parents(
    commerce_database: Path, tmp_path: Path, column: str
) -> None:
    before = _snapshots(commerce_database)
    rows = _rows("order_items")
    rows[0][column] = "unknown-parent"
    source = _write(tmp_path / "orphan.csv", rows)
    with pytest.raises(ValueError, match="Items with no matching"):
        load_commerce("order_items", source, commerce_database)
    assert _snapshots(commerce_database) == before


@pytest.mark.parametrize(
    "table,column,value",
    [
        ("order_items", "price", "0.105"),
        ("order_items", "price", "10000000000000000.00"),
        ("order_items", "freight_value", "-1.00"),
        ("order_items", "order_item_id", "1.5"),
        ("order_items", "order_item_id", "2147483648"),
        ("products", "product_weight_g", "1.1"),
        ("products", "product_weight_g", "-1"),
        ("sellers", "seller_zip_code_prefix", "1234"),
        ("order_items", "shipping_limit_date", "bad-date"),
    ],
)
def test_invalid_values_roll_back_all_snapshots(
    commerce_database: Path, tmp_path: Path, table: str, column: str, value: str
) -> None:
    before = _snapshots(commerce_database)
    rows = _rows(table)
    rows[0][column] = value
    source = _write(tmp_path / "invalid.csv", rows)
    with pytest.raises((ValueError, duckdb.Error)):
        load_commerce(table, source, commerce_database)
    assert _snapshots(commerce_database) == before


@pytest.mark.parametrize(
    "column",
    [
        "order_id",
        "order_item_id",
        "product_id",
        "seller_id",
        "shipping_limit_date",
        "price",
        "freight_value",
    ],
)
def test_required_item_fields_cannot_be_blank(
    commerce_database: Path, tmp_path: Path, column: str
) -> None:
    before = _snapshots(commerce_database)
    rows = _rows("order_items")
    rows[0][column] = " \t\u00a0 "
    source = _write(tmp_path / "blank.csv", rows)
    with pytest.raises(duckdb.ConstraintException):
        load_commerce("order_items", source, commerce_database)
    assert _snapshots(commerce_database) == before


def test_equivalent_item_numbers_collide_on_the_typed_key(
    commerce_database: Path, tmp_path: Path
) -> None:
    before = _snapshots(commerce_database)
    rows = _rows("order_items")
    rows[1]["order_item_id"] = "1.0"
    source = _write(tmp_path / "duplicate.csv", rows)
    with pytest.raises(duckdb.ConstraintException):
        load_commerce("order_items", source, commerce_database)
    assert _snapshots(commerce_database) == before


@pytest.mark.parametrize("table", ["products", "sellers", "order_items"])
def test_bom_reordered_headers_and_quoted_path(
    commerce_database: Path, tmp_path: Path, table: str
) -> None:
    before = _snapshots(commerce_database)
    rows = _rows(table)
    source = _write(
        tmp_path / "source'file.csv", rows, list(reversed(list(rows[0]))), "utf-8-sig"
    )
    load_commerce(table, source, commerce_database)
    assert _snapshots(commerce_database) == before


@pytest.mark.parametrize("table", ["products", "sellers", "order_items"])
def test_empty_source_does_not_replace_valid_snapshot(
    commerce_database: Path, tmp_path: Path, table: str
) -> None:
    before = _snapshots(commerce_database)
    source = tmp_path / "empty.csv"
    source.write_text(",".join(_rows(table)[0]) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no data records"):
        load_commerce(table, source, commerce_database)
    assert _snapshots(commerce_database) == before


def test_items_require_all_three_parent_tables(tmp_path: Path) -> None:
    database = tmp_path / "empty.duckdb"
    with pytest.raises(ValueError, match="required parent tables"):
        load_commerce("order_items", FIXTURES / "order_items_small.csv", database)
    with duckdb.connect(str(database), read_only=True) as connection:
        assert (
            connection.execute(
                "SELECT COUNT(*) FROM information_schema.tables "
                "WHERE table_schema='staging'"
            ).fetchone()[0]
            == 0
        )


def test_zero_product_metadata_is_preserved(
    commerce_database: Path, tmp_path: Path
) -> None:
    rows = _rows("products")
    rows[0]["product_weight_g"] = "0.0"
    source = _write(tmp_path / "zero.csv", rows)
    load_commerce("products", source, commerce_database)
    assert _snapshots(commerce_database)["products"][0][5] == 0


def test_catalog_cli_runs_outside_repo(commerce_database: Path, tmp_path: Path) -> None:
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "ai_business_analyst.data.load_commerce",
            "order_items",
            str(FIXTURES / "order_items_small.csv"),
            "--database",
            str(commerce_database),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )
    result = json.loads(completed.stdout)
    assert result["row_count"] == 3
    assert result["reference_checks"].pop("payments_orders") is False
    assert all(result["reference_checks"].values())


def test_unknown_table_is_rejected_without_database_creation(tmp_path: Path) -> None:
    database = tmp_path / "unused.duckdb"
    with pytest.raises(ValueError, match="Unknown commerce table"):
        load_commerce("orders", FIXTURES / "orders_small.csv", database)
    assert not database.exists()

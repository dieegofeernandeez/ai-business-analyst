"""Verify the initial data dependencies together without external data or services."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import duckdb
import pytest
from pydantic import BaseModel


class AggregateResult(BaseModel):
    """Test-only contract for a synthetic analytical result."""

    order_count: int
    total_value: Decimal
    first_purchase_date: date


def test_data_stack_round_trips_dates_and_monetary_values(tmp_path: Path) -> None:
    """Exercise persistence, read-only access, validation, and DataFrame conversion."""
    database_path = tmp_path / "smoke.duckdb"

    with duckdb.connect(str(database_path)) as connection:
        connection.execute(
            "CREATE TABLE sales (purchase_date DATE, amount DECIMAL(12, 2))"
        )
        connection.executemany(
            "INSERT INTO sales VALUES (?, ?)",
            [
                (date(2018, 1, 1), Decimal("10.10")),
                (date(2018, 1, 2), Decimal("20.20")),
            ],
        )

    query = """
        SELECT
            COUNT(*) AS order_count,
            SUM(amount) AS total_value,
            MIN(purchase_date) AS first_purchase_date
        FROM sales
    """

    with duckdb.connect(str(database_path), read_only=True) as connection:
        cursor = connection.execute(query)
        assert cursor.description is not None
        row = cursor.fetchone()
        assert row is not None
        columns = [column[0] for column in cursor.description]
        result = AggregateResult.model_validate(dict(zip(columns, row, strict=True)))
        frame = connection.execute(query).df()

    assert result.order_count == 2
    assert result.total_value == Decimal("30.30")
    assert result.first_purchase_date == date(2018, 1, 1)
    assert frame.shape == (1, 3)
    assert frame.loc[0, "order_count"] == 2
    assert frame.loc[0, "total_value"] == pytest.approx(30.30)
    assert frame.loc[0, "first_purchase_date"].date() == date(2018, 1, 1)

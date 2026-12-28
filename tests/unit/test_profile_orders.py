"""Verify profiling behavior with independently created synthetic source records."""

import csv
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

from ai_business_analyst.data.profile_orders import profile_orders

FIXTURE = Path(__file__).parents[1] / "fixtures" / "orders_small.csv"


def test_profiles_synthetic_orders_without_changing_the_source() -> None:
    original = FIXTURE.read_bytes()

    result = profile_orders(FIXTURE)

    assert result.row_count == 2
    assert result.identifiers["order_id"].distinct_count == 2
    assert result.identifiers["order_id"].duplicate_rows == 0
    assert result.identifiers["customer_id"].distinct_count == 2
    assert result.status_counts == {"canceled": 1, "delivered": 1}
    assert result.null_counts["order_approved_at"] == 1
    assert result.null_counts["order_delivered_carrier_date"] == 1
    assert result.null_counts["order_delivered_customer_date"] == 1
    purchased = result.timestamps["order_purchase_timestamp"]
    assert purchased.valid_count == 2
    assert purchased.invalid_count == 0
    assert purchased.minimum == datetime(2018, 1, 1, 10)
    assert purchased.maximum == datetime(2018, 1, 2, 10)
    assert not any(result.chronology_violations.values())
    assert not any(result.quality_flags.values())
    assert FIXTURE.read_bytes() == original


def test_reports_duplicates_invalid_dates_and_chronology_without_dropping_rows(
    tmp_path: Path,
) -> None:
    with FIXTURE.open(newline="") as source:
        rows = list(csv.DictReader(source))
    rows[1]["order_id"] = rows[0]["order_id"]
    rows[0]["order_approved_at"] = "2017-12-31 10:00:00"
    rows[0]["order_delivered_customer_date"] = "not-a-date"
    path = tmp_path / "anomalies.csv"
    with path.open("w", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    result = profile_orders(path)

    assert result.row_count == 2
    assert result.identifiers["order_id"].distinct_count == 1
    assert result.identifiers["order_id"].duplicate_rows == 1
    assert result.timestamps["order_delivered_customer_date"].invalid_count == 1
    assert result.null_counts["order_delivered_customer_date"] == 1
    assert result.chronology_violations["approval_before_purchase"] == 1
    assert result.quality_flags["delivered_without_valid_customer_delivery"] == 1


def test_accepts_a_utf8_bom_without_modifying_source_bytes(tmp_path: Path) -> None:
    original = b"\xef\xbb\xbf" + FIXTURE.read_bytes()
    path = tmp_path / "with-bom.csv"
    path.write_bytes(original)

    result = profile_orders(path)

    assert result.columns[0] == "order_id"
    assert result.row_count == 2
    assert result.identifiers["order_id"].distinct_count == 2
    assert path.read_bytes() == original


def test_blank_identifiers_are_counted_as_nulls_rather_than_duplicates(
    tmp_path: Path,
) -> None:
    with FIXTURE.open(newline="") as source:
        rows = list(csv.DictReader(source))
    rows[0]["order_id"] = ""
    rows[1]["order_id"] = " "
    path = tmp_path / "blanks.csv"
    with path.open("w", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    result = profile_orders(path)

    assert result.row_count == 2
    assert result.null_counts["order_id"] == 2
    assert result.identifiers["order_id"].distinct_count == 0
    assert result.identifiers["order_id"].duplicate_rows == 0


@pytest.mark.parametrize("header_change", ["missing", "duplicate", "unexpected"])
def test_rejects_incompatible_headers(tmp_path: Path, header_change: str) -> None:
    header = FIXTURE.read_text().splitlines()[0].split(",")
    if header_change == "missing":
        header.pop()
    elif header_change == "duplicate":
        header[-1] = header[0]
    else:
        header[-1] = "unexpected_column"
    path = tmp_path / "bad-header.csv"
    path.write_text(",".join(header) + "\n")

    with pytest.raises(ValueError, match="eight columns once"):
        profile_orders(path)


@pytest.mark.parametrize("field_count", [7, 9])
def test_rejects_records_with_the_wrong_number_of_fields(
    tmp_path: Path, field_count: int
) -> None:
    header = FIXTURE.read_text().splitlines()[0]
    path = tmp_path / "bad-record.csv"
    path.write_text(header + "\n" + ",".join(["value"] * field_count) + "\n")

    with pytest.raises(ValueError, match="CSV record 2"):
        profile_orders(path)


def test_rejects_a_file_without_a_header(tmp_path: Path) -> None:
    path = tmp_path / "empty.csv"
    path.write_text("")

    with pytest.raises(ValueError, match="eight columns once"):
        profile_orders(path)


def test_command_outputs_json_from_outside_the_repository(tmp_path: Path) -> None:
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "ai_business_analyst.data.profile_orders",
            str(FIXTURE),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )

    result = json.loads(completed.stdout)
    assert result["row_count"] == 2
    assert result["status_counts"] == {"canceled": 1, "delivered": 1}
    assert "customer-001" not in completed.stdout

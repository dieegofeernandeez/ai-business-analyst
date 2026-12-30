"""Check payment grain, typed-key candidates, and exact source observations."""

import csv
import hashlib
import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from ai_business_analyst.data.payments_schema import PAYMENT_COLUMNS
from ai_business_analyst.data.profile_payments import profile_payments

FIXTURE = Path(__file__).parents[1] / "fixtures" / "payments_small.csv"


def _rows() -> list[dict[str, str]]:
    with FIXTURE.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def _write(
    path: Path,
    rows: list[dict[str, str]],
    *,
    columns: tuple[str, ...] = PAYMENT_COLUMNS,
    encoding: str = "utf-8",
) -> Path:
    with path.open("w", encoding=encoding, newline="") as target:
        writer = csv.DictWriter(target, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_distinguishes_order_repetitions_from_duplicate_payment_keys() -> None:
    original = FIXTURE.read_bytes()
    result = profile_payments(FIXTURE)

    assert result.row_count == 4
    assert not any(result.null_counts.values())
    assert result.order_ids.distinct_count == 3
    assert result.order_ids.duplicate_rows == 1
    assert result.candidate_key.distinct_count == 4
    assert (
        result.candidate_key.duplicate_rows == result.candidate_key_excluded_rows == 0
    )
    assert result.orders_with_multiple_payment_records == 1
    assert result.maximum_payment_records_per_order == 2
    assert result.payment_records_per_order_counts == {1: 2, 2: 1}
    assert result.source_sha256 == hashlib.sha256(original).hexdigest()
    assert FIXTURE.read_bytes() == original


def test_exact_totals_zero_values_and_installments_are_separate_observations() -> None:
    result = profile_payments(FIXTURE)

    assert result.numbers["payment_value"].total == Decimal("10.30")
    assert result.numbers["payment_value"].minimum == Decimal("0.00")
    assert result.numbers["payment_value"].maximum == Decimal("10.00")
    assert result.numbers["payment_value"].valid_count == 4
    assert result.numbers["payment_value"].invalid_count == 0
    assert result.zero_value_records == result.zero_installment_records == 1
    assert result.installment_counts == {0: 1, 1: 1, 3: 1, 12: 1}
    assert result.payment_type_counts == {
        "credit_card": 2,
        "not_defined": 1,
        "voucher": 1,
    }
    # A row specifying twelve installments is still one payment record.
    assert result.maximum_payment_records_per_order == 2


@pytest.mark.parametrize("sequence", ["1", "01", "+1", "1.0"])
def test_detects_duplicate_composite_keys_after_exact_integer_conversion(
    tmp_path: Path, sequence: str
) -> None:
    rows = _rows()
    rows[1]["payment_sequential"] = sequence
    result = profile_payments(_write(tmp_path / "duplicates.csv", rows))

    assert result.row_count == 4
    assert result.candidate_key.distinct_count == 3
    assert result.candidate_key.duplicate_rows == 1
    assert result.candidate_key_excluded_rows == 0


@pytest.mark.parametrize("column", PAYMENT_COLUMNS)
@pytest.mark.parametrize("blank", ["", " \t\u00a0 "])
def test_reports_blanks_separately_and_retains_records(
    tmp_path: Path, column: str, blank: str
) -> None:
    rows = _rows()
    rows[0][column] = blank
    result = profile_payments(_write(tmp_path / "blanks.csv", rows))

    assert result.row_count == 4
    assert result.null_counts[column] == 1
    assert result.candidate_key_excluded_rows == int(
        column in {"order_id", "payment_sequential"}
    )
    for field, summary in result.numbers.items():
        assert (
            summary.valid_count + summary.invalid_count + result.null_counts[field] == 4
        )
        assert summary.invalid_count == 0


@pytest.mark.parametrize(
    "column,value",
    [
        ("payment_sequential", "0"),
        ("payment_sequential", "-1"),
        ("payment_sequential", "1.5"),
        ("payment_sequential", "1e0"),
        ("payment_sequential", "2147483648"),
        ("payment_sequential", "１"),
        ("payment_installments", "-1"),
        ("payment_installments", "1.5"),
        ("payment_installments", "2147483648"),
        ("payment_installments", "NaN"),
        ("payment_value", "-0.01"),
        ("payment_value", "0.105"),
        ("payment_value", "1e2"),
        ("payment_value", "NaN"),
        ("payment_value", "Infinity"),
        ("payment_value", "10000000000000000.00"),
        ("payment_value", " 1.00"),
        ("payment_value", "1.00 "),
        ("payment_value", "1,00"),
    ],
)
def test_reports_invalid_numbers_without_rounding_or_dropping_rows(
    tmp_path: Path, column: str, value: str
) -> None:
    rows = _rows()
    rows[0][column] = value
    result = profile_payments(_write(tmp_path / "invalid.csv", rows))

    assert result.row_count == 4
    assert result.null_counts[column] == 0
    assert result.numbers[column].invalid_count == 1
    assert result.numbers[column].valid_count == 3
    assert result.orders_with_multiple_payment_records == 1
    assert result.candidate_key_excluded_rows == int(column == "payment_sequential")
    if column == "payment_value":
        assert result.numbers[column].total == Decimal("10.20")


def test_accepts_exact_integral_metadata_and_maximum_money(tmp_path: Path) -> None:
    rows = _rows()
    rows[0].update(
        payment_sequential="01.0",
        payment_installments="3.0",
        payment_value="9999999999999999.99",
    )
    result = profile_payments(_write(tmp_path / "exact.csv", rows))

    assert not any(summary.invalid_count for summary in result.numbers.values())
    assert result.candidate_key_excluded_rows == 0
    assert result.numbers["payment_value"].total == Decimal("10000000000000010.19")
    assert result.installment_counts[3] == 1


def test_preserves_nonblank_identifiers_and_open_payment_labels(tmp_path: Path) -> None:
    rows = _rows()
    rows[1]["order_id"] = "1"
    rows[2]["order_id"] = " 0001"
    rows[0]["payment_type"] = "future_method\nwith_description "
    result = profile_payments(_write(tmp_path / "text.csv", rows))

    assert result.order_ids.distinct_count == 4
    assert result.orders_with_multiple_payment_records == 0
    assert result.payment_type_counts["future_method\nwith_description "] == 1
    assert result.payment_type_counts["not_defined"] == 1


@pytest.mark.parametrize("change", ["missing", "duplicate", "unexpected", "empty"])
def test_rejects_incompatible_or_absent_headers(tmp_path: Path, change: str) -> None:
    columns = list(PAYMENT_COLUMNS)
    if change == "missing":
        columns.pop()
    elif change == "duplicate":
        columns[-1] = columns[0]
    elif change == "unexpected":
        columns[-1] = "unknown_column"
    path = tmp_path / "bad-header.csv"
    path.write_text("" if change == "empty" else ",".join(columns) + "\n")

    with pytest.raises(ValueError, match="five columns once"):
        profile_payments(path)


@pytest.mark.parametrize("width", [4, 6])
def test_rejects_inconsistent_record_widths(tmp_path: Path, width: int) -> None:
    path = tmp_path / "bad-record.csv"
    path.write_text(
        ",".join(PAYMENT_COLUMNS) + "\n" + ",".join(["value"] * width) + "\n"
    )
    with pytest.raises(ValueError, match="CSV record 2"):
        profile_payments(path)


def test_rejects_malformed_quoted_records(tmp_path: Path) -> None:
    path = tmp_path / "bad-quotes.csv"
    path.write_text(",".join(PAYMENT_COLUMNS) + '\n"unterminated')
    with pytest.raises(csv.Error):
        profile_payments(path)


def test_header_only_source_has_empty_summaries(tmp_path: Path) -> None:
    result = profile_payments(_write(tmp_path / "header-only.csv", []))
    assert result.row_count == result.candidate_key_excluded_rows == 0
    assert result.order_ids.distinct_count == result.candidate_key.distinct_count == 0
    assert result.maximum_payment_records_per_order == 0
    assert result.orders_with_multiple_payment_records == 0
    assert result.payment_type_counts == result.payment_records_per_order_counts == {}
    assert result.zero_value_records == result.zero_installment_records == 0
    assert result.installment_counts == {}
    for summary in result.numbers.values():
        assert summary.valid_count == summary.invalid_count == 0
        assert summary.minimum is summary.maximum is None
        assert summary.total == Decimal("0")


def test_bom_and_reordered_headers_preserve_named_observations(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "reordered.csv",
        _rows(),
        columns=tuple(reversed(PAYMENT_COLUMNS)),
        encoding="utf-8-sig",
    )
    result = profile_payments(path)
    expected = profile_payments(FIXTURE)
    exclude = {"source_file", "source_sha256", "columns"}
    assert result.model_dump(exclude=exclude) == expected.model_dump(exclude=exclude)
    assert result.columns == list(reversed(PAYMENT_COLUMNS))


def test_cli_runs_outside_repo_without_source_identifiers_or_warehouse(
    tmp_path: Path,
) -> None:
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "ai_business_analyst.data.profile_payments",
            str(FIXTURE),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )
    result = json.loads(completed.stdout)
    assert result["row_count"] == 4
    assert result["numbers"]["payment_value"]["total"] == "10.30"
    assert '"0001"' not in completed.stdout
    assert '"0002"' not in completed.stdout
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("missing", [True, False])
def test_cli_reports_source_errors_without_partial_json(
    tmp_path: Path, missing: bool
) -> None:
    path = tmp_path / "bad.csv"
    if not missing:
        path.write_text("unknown_column\n")
    completed = subprocess.run(
        [sys.executable, "-m", "ai_business_analyst.data.profile_payments", str(path)],
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 2
    assert not completed.stdout
    assert "error:" in completed.stderr

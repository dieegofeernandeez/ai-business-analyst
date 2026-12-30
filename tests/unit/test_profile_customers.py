"""Verify customer inspection with independently created synthetic CSVs."""

import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

from ai_business_analyst.data.profile_customers import profile_customers

FIXTURE = Path(__file__).parents[1] / "fixtures" / "customers_small.csv"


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
        columns = FIXTURE.read_text(encoding="utf-8").splitlines()[0].split(",")
    with path.open("w", encoding=encoding, newline="") as target:
        writer = csv.DictWriter(target, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_profiles_customer_records_and_expected_logical_identity_repetitions() -> None:
    original = FIXTURE.read_bytes()

    result = profile_customers(FIXTURE)

    assert result.row_count == 3
    assert not any(result.null_counts.values())
    assert result.identifiers["customer_id"].distinct_count == 3
    assert result.identifiers["customer_id"].duplicate_rows == 0
    assert result.identifiers["customer_unique_id"].distinct_count == 2
    assert result.identifiers["customer_unique_id"].duplicate_rows == 1
    assert result.logical_customers_with_multiple_records == 1
    assert result.maximum_records_per_logical_customer == 2
    assert result.postal_prefixes.valid_count == 3
    assert result.postal_prefixes.invalid_count == 0
    assert result.postal_prefixes.length_counts == {5: 3}
    assert result.postal_prefixes.leading_zero_count == 2
    assert result.distinct_city_names == 3
    assert result.state_counts == {"PE": 1, "SP": 2}
    assert FIXTURE.read_bytes() == original


def test_reports_duplicate_record_ids_without_dropping_rows(tmp_path: Path) -> None:
    rows = _fixture_rows()
    rows[1]["customer_id"] = rows[0]["customer_id"]
    path = _write_csv(tmp_path / "duplicates.csv", rows)

    result = profile_customers(path)

    assert result.row_count == 3
    assert result.identifiers["customer_id"].distinct_count == 2
    assert result.identifiers["customer_id"].duplicate_rows == 1


def test_identifier_values_keep_leading_zeroes_and_are_not_normalized(
    tmp_path: Path,
) -> None:
    rows = _fixture_rows()
    rows[0]["customer_id"] = "0001"
    rows[1]["customer_id"] = "1"
    path = _write_csv(tmp_path / "identifiers.csv", rows)

    result = profile_customers(path)

    assert result.identifiers["customer_id"].distinct_count == 3
    assert result.identifiers["customer_id"].duplicate_rows == 0


@pytest.mark.parametrize(
    "column",
    [
        "customer_id",
        "customer_unique_id",
        "customer_zip_code_prefix",
        "customer_city",
        "customer_state",
    ],
)
@pytest.mark.parametrize("blank", ["", " \t\u00a0 "])
def test_reports_blank_cells_without_dropping_records(
    tmp_path: Path, column: str, blank: str
) -> None:
    rows = _fixture_rows()
    rows[0][column] = blank
    path = _write_csv(tmp_path / "blanks.csv", rows)

    result = profile_customers(path)

    assert result.row_count == 3
    assert result.null_counts[column] == 1
    if column == "customer_id":
        assert result.identifiers[column].distinct_count == 2
        assert result.identifiers[column].duplicate_rows == 0
    if column == "customer_zip_code_prefix":
        assert result.postal_prefixes.valid_count == 2
        assert result.postal_prefixes.invalid_count == 0
        assert result.postal_prefixes.length_counts == {5: 2}


@pytest.mark.parametrize(
    "prefix", ["1234", "123456", "12a45", "１２３４５", " 01234", "01234 "]
)
def test_reports_nonblank_invalid_prefixes_without_trimming_or_numeric_conversion(
    tmp_path: Path, prefix: str
) -> None:
    rows = _fixture_rows()
    rows[0]["customer_zip_code_prefix"] = prefix
    path = _write_csv(tmp_path / "invalid-prefix.csv", rows)

    result = profile_customers(path)

    assert result.row_count == 3
    assert result.null_counts["customer_zip_code_prefix"] == 0
    assert result.postal_prefixes.valid_count == 2
    assert result.postal_prefixes.invalid_count == 1
    assert sum(result.postal_prefixes.length_counts.values()) == 3
    assert result.postal_prefixes.leading_zero_count == 1


@pytest.mark.parametrize("header_change", ["missing", "duplicate", "unexpected"])
def test_rejects_incompatible_headers(tmp_path: Path, header_change: str) -> None:
    header = FIXTURE.read_text(encoding="utf-8").splitlines()[0].split(",")
    if header_change == "missing":
        header.pop()
    elif header_change == "duplicate":
        header[-1] = header[0]
    else:
        header[-1] = "unexpected_column"
    path = tmp_path / "bad-header.csv"
    path.write_text(",".join(header) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="five columns once"):
        profile_customers(path)


def test_rejects_an_empty_file_without_a_header(tmp_path: Path) -> None:
    path = tmp_path / "empty.csv"
    path.write_text("", encoding="utf-8")

    with pytest.raises(ValueError, match="five columns once"):
        profile_customers(path)


@pytest.mark.parametrize("field_count", [4, 6])
def test_rejects_records_with_the_wrong_number_of_fields(
    tmp_path: Path, field_count: int
) -> None:
    header = FIXTURE.read_text(encoding="utf-8").splitlines()[0]
    path = tmp_path / "bad-record.csv"
    path.write_text(
        header + "\n" + ",".join(["value"] * field_count) + "\n", encoding="utf-8"
    )

    with pytest.raises(ValueError, match="CSV record 2"):
        profile_customers(path)


def test_accepts_reordered_columns_and_utf8_bom(tmp_path: Path) -> None:
    rows = _fixture_rows()
    path = _write_csv(
        tmp_path / "reordered.csv",
        rows,
        columns=list(reversed(list(rows[0]))),
        encoding="utf-8-sig",
    )
    original = path.read_bytes()

    result = profile_customers(path)

    assert result.columns[0] == "customer_state"
    assert result.row_count == 3
    assert result.identifiers["customer_id"].distinct_count == 3
    assert result.postal_prefixes.leading_zero_count == 2
    assert result.state_counts == {"PE": 1, "SP": 2}
    assert path.read_bytes() == original


def test_header_only_source_has_zero_counts(tmp_path: Path) -> None:
    path = _write_csv(tmp_path / "header-only.csv", [])

    result = profile_customers(path)

    assert result.row_count == 0
    assert result.logical_customers_with_multiple_records == 0
    assert result.maximum_records_per_logical_customer == 0
    assert result.postal_prefixes.valid_count == 0
    assert result.postal_prefixes.invalid_count == 0
    assert result.postal_prefixes.length_counts == {}
    assert result.state_counts == {}


def test_command_outputs_aggregate_json_outside_the_repository(tmp_path: Path) -> None:
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "ai_business_analyst.data.profile_customers",
            str(FIXTURE),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )

    result = json.loads(completed.stdout)
    assert result["row_count"] == 3
    assert result["identifiers"]["customer_unique_id"]["distinct_count"] == 2
    assert "customer-001" not in completed.stdout
    assert "logical-001" not in completed.stdout


def test_command_reports_invalid_structure_with_nonzero_exit(tmp_path: Path) -> None:
    path = tmp_path / "bad.csv"
    path.write_text("unexpected_column\n", encoding="utf-8")

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "ai_business_analyst.data.profile_customers",
            str(path),
        ],
        capture_output=True,
        text=True,
    )

    assert completed.returncode == 2
    assert not completed.stdout
    assert "five columns once" in completed.stderr

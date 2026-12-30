"""Shared source-path and bulk CSV preparation for trusted ingestion tools."""

from pathlib import Path

import duckdb

# Match Python str.strip() whitespace, including Unicode separators and controls.
_BLANK_PATTERN = r"[\s\p{Z}\x{000B}\x{0085}\x{001C}-\x{001F}]*"


def resolve_ingestion_paths(csv_path: Path, database_path: Path) -> tuple[Path, Path]:
    """Resolve local paths and prevent opening the original CSV as a database."""
    source_path = csv_path.resolve()
    target_path = database_path.resolve()
    if source_path == target_path or (
        target_path.exists() and source_path.samefile(target_path)
    ):
        raise ValueError("Source CSV and database must be different files.")
    return source_path, target_path


def read_normalized_csv(
    connection: duckdb.DuckDBPyConnection,
    source_path: Path,
    columns: list[str],
) -> duckdb.DuckDBPyRelation:
    """Read explicit text columns and normalize only blank cells to NULL.

    Callers must validate column names against their application-owned contract.
    Paths and source values are passed through the reader API, not SQL strings.
    """
    incoming = connection.read_csv(
        str(source_path),
        header=True,
        auto_detect=False,
        columns=dict.fromkeys(columns, "VARCHAR"),
        delimiter=",",
        quotechar='"',
        escapechar='"',
        na_values="",
        null_padding=False,
        strict_mode=True,
        ignore_errors=False,
    )
    return incoming.project(
        ", ".join(
            f"CASE WHEN regexp_full_match({column}, '{_BLANK_PATTERN}') "
            f"THEN NULL ELSE {column} END AS {column}"
            for column in columns
        )
    )

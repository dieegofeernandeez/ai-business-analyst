"""Run fixed reference questions and verify exact saved answers without an LLM."""

import argparse
import json
from datetime import date
from decimal import Decimal
from importlib.resources import files
from pathlib import Path
from typing import Literal

import duckdb
from pydantic import BaseModel, TypeAdapter

from ai_business_analyst.analysis.reconciliation import reconciliation_sql


class ReferenceQuestion(BaseModel):
    id: str
    question: str
    grain: str
    assumptions: list[str]
    outcome: Literal["answer", "insufficient_data"] = "answer"
    reason: str | None = None
    sql_resource: str | None


QUESTIONS = (
    ReferenceQuestion(
        id="orders_by_status",
        question="How many orders have each recorded status?",
        grain="One row per status",
        assumptions=["All orders in the static snapshot."],
        sql_resource="orders_by_status.sql",
    ),
    ReferenceQuestion(
        id="monthly_delivered_item_value",
        question="What is delivered merchandise value by purchase month?",
        grain="One row per represented purchase month",
        assumptions=[
            "Delivered status; purchase month; freight excluded; "
            "months without eligible items omitted."
        ],
        sql_resource="monthly_delivered_item_value.sql",
    ),
    ReferenceQuestion(
        id="payments_by_type",
        question="What amounts are recorded for each payment method?",
        grain="One row per payment label",
        assumptions=[
            "All statuses; sum each payment row once; "
            "order counts can overlap across methods."
        ],
        sql_resource="payments_by_type.sql",
    ),
    ReferenceQuestion(
        id="orders_without_payments",
        question="Which statuses have orders without payment records?",
        grain="One row per represented status",
        assumptions=["Missing records differ from recorded zero amounts."],
        sql_resource="orders_without_payments.sql",
    ),
    ReferenceQuestion(
        id="payment_reconciliation",
        question="How do payments compare with item prices plus freight per order?",
        grain="One row per comparison status",
        assumptions=[
            "All orders; aggregate each child first; exact cents; "
            "missing amounts stay null; differences do not establish causes."
        ],
        sql_resource="reconciliation_summary.sql",
    ),
    ReferenceQuestion(
        id="net_profit",
        question="What was net profit?",
        grain="Unavailable",
        assumptions=[
            "The supplied schema lacks costs and a complete fee/refund ledger."
        ],
        outcome="insufficient_data",
        reason=(
            "Net profit cannot be established from the available "
            "sources and definitions."
        ),
        sql_resource=None,
    ),
)


class ReferenceAnswer(BaseModel):
    definition: ReferenceQuestion
    rows: list[dict[str, str | int | None]]


def _json_value(value: object) -> str | int | None:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, date):
        return value.isoformat()
    if value is None or isinstance(value, (str, int)):
        return value
    raise TypeError(f"Unsupported reference value type: {type(value).__name__}")


def reference_answers(database_path: Path) -> list[ReferenceAnswer]:
    """Use a single read-only connection and only the bundled query catalog.

    The insufficient-data example is explicitly authored, not an implemented
    natural-language classifier or a live evaluation of model behavior.
    """
    answers = []
    resources = files("ai_business_analyst.data").joinpath("sql", "marts")
    with duckdb.connect(str(database_path), read_only=True) as connection:
        for definition in QUESTIONS:
            rows = []
            if definition.sql_resource is not None:
                query = (
                    reconciliation_sql(summary=True)
                    if definition.id == "payment_reconciliation"
                    else resources.joinpath(definition.sql_resource).read_text(
                        encoding="utf-8"
                    )
                )
                cursor = connection.execute(query)
                columns = [column[0] for column in cursor.description]
                rows = [
                    dict(
                        zip(columns, (_json_value(value) for value in row), strict=True)
                    )
                    for row in cursor.fetchall()
                ]
            answers.append(ReferenceAnswer(definition=definition, rows=rows))
    return answers


def verify_reference_answers(database_path: Path, expected_path: Path) -> None:
    """Compare exact results and definitions; never execute SQL from the JSON."""
    expected = TypeAdapter(list[ReferenceAnswer]).validate_json(
        expected_path.read_text(encoding="utf-8")
    )
    if reference_answers(database_path) != expected:
        raise ValueError("Reference answers differ from the expected snapshot.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database",
        type=Path,
        default=Path("data/warehouse/ai_business_analyst.duckdb"),
    )
    parser.add_argument("--expected", type=Path)
    args = parser.parse_args()
    try:
        if args.expected:
            verify_reference_answers(args.database, args.expected)
            print(
                json.dumps({"matches_expected": True, "question_count": len(QUESTIONS)})
            )
        else:
            print(
                TypeAdapter(list[ReferenceAnswer])
                .dump_json(reference_answers(args.database), indent=2)
                .decode()
            )
    except (OSError, ValueError, duckdb.Error) as error:
        parser.exit(2, f"error: {error}\n")


if __name__ == "__main__":
    main()

"""Payments source structure; storage and relationship policy are a later step."""

PAYMENT_COLUMNS = (
    "order_id",
    "payment_sequential",
    "payment_type",
    "payment_installments",
    "payment_value",
)
PAYMENT_NUMERIC_COLUMNS = (
    "payment_sequential",
    "payment_installments",
    "payment_value",
)


def validate_payment_columns(columns: list[str] | None) -> list[str]:
    """Require every known payment column exactly once, in any source order."""
    if (
        columns is None
        or len(columns) != len(PAYMENT_COLUMNS)
        or set(columns) != set(PAYMENT_COLUMNS)
    ):
        raise ValueError("Payments CSV must contain each of the five columns once.")
    return columns

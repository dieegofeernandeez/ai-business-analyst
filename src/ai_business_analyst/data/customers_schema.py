"""Customers CSV contract for source profiling and subsequent typed ingestion."""

CUSTOMER_COLUMNS = (
    "customer_id",
    "customer_unique_id",
    "customer_zip_code_prefix",
    "customer_city",
    "customer_state",
)


def validate_customer_columns(columns: list[str] | None) -> list[str]:
    """Require every known customer column exactly once, in any source order."""
    if (
        columns is None
        or len(columns) != len(CUSTOMER_COLUMNS)
        or set(columns) != set(CUSTOMER_COLUMNS)
    ):
        raise ValueError("Customers CSV must contain each of the five columns once.")
    return columns

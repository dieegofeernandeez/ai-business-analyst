"""Orders CSV contract shared by source profiling and typed ingestion."""

ORDER_COLUMNS = (
    "order_id",
    "customer_id",
    "order_status",
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date",
)
TIMESTAMP_COLUMNS = ORDER_COLUMNS[3:]
TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"


def validate_order_columns(columns: list[str] | None) -> list[str]:
    """Require every known orders column exactly once, in any source order."""
    if (
        columns is None
        or len(columns) != len(ORDER_COLUMNS)
        or set(columns) != set(ORDER_COLUMNS)
    ):
        raise ValueError("Orders CSV must contain each of the eight columns once.")
    return columns

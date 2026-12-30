"""Relationship checks performed inside the ingestion caller's transaction."""

import duckdb

_RULES = (
    (
        "payments_orders",
        "order_payments",
        "order_id",
        "orders",
        "order_id",
        "Payments with no matching order",
    ),
    (
        "orders_customers",
        "orders",
        "customer_id",
        "customers",
        "customer_id",
        "Orders with no matching customer",
    ),
    (
        "items_orders",
        "order_items",
        "order_id",
        "orders",
        "order_id",
        "Items with no matching order",
    ),
    (
        "items_products",
        "order_items",
        "product_id",
        "products",
        "product_id",
        "Items with no matching product",
    ),
    (
        "items_sellers",
        "order_items",
        "seller_id",
        "sellers",
        "seller_id",
        "Items with no matching seller",
    ),
)


def validate_warehouse_references(
    connection: duckdb.DuckDBPyConnection,
) -> dict[str, bool]:
    """Validate every available application-owned edge in the current transaction."""
    tables = {
        row[0]
        for row in connection.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'staging'"
        ).fetchall()
    }
    checks = {}
    for name, child, child_key, parent, parent_key, label in _RULES:
        checks[name] = child in tables and parent in tables
        if not checks[name]:
            continue
        row = connection.execute(f"""
            SELECT COUNT(*) FROM staging.{child} AS child
            LEFT JOIN staging.{parent} AS parent
                ON child.{child_key} = parent.{parent_key}
            WHERE parent.{parent_key} IS NULL
        """).fetchone()
        assert row is not None
        if row[0]:
            raise ValueError(f"{label}: {row[0]}; load not committed.")
    return checks


def validate_order_customer_references(connection: duckdb.DuckDBPyConnection) -> bool:
    """Check every available edge; return the orders/customer check status.

    This is a pipeline check, not a persistent database foreign-key constraint.
    It must be called after inserting the replacement snapshot and before commit.
    """
    return validate_warehouse_references(connection)["orders_customers"]

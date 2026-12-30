"""Application-owned source contracts for items and their two catalog tables."""

from dataclasses import dataclass

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"


@dataclass(frozen=True)
class CommerceSpec:
    """Fixed contract selected from an allowlist, never supplied as arbitrary SQL."""

    columns: tuple[str, ...]
    key: tuple[str, ...]
    required: tuple[str, ...]
    integers: tuple[str, ...] = ()
    money: tuple[str, ...] = ()
    timestamps: tuple[str, ...] = ()
    postal_prefixes: tuple[str, ...] = ()
    required_parents: tuple[str, ...] = ()


ITEM_COLUMNS = (
    "order_id",
    "order_item_id",
    "product_id",
    "seller_id",
    "shipping_limit_date",
    "price",
    "freight_value",
)
SPECS = {
    "order_items": CommerceSpec(
        columns=ITEM_COLUMNS,
        key=("order_id", "order_item_id"),
        required=ITEM_COLUMNS,
        integers=("order_item_id",),
        money=("price", "freight_value"),
        timestamps=("shipping_limit_date",),
        required_parents=("orders", "products", "sellers"),
    ),
    "products": CommerceSpec(
        columns=(
            "product_id",
            "product_category_name",
            "product_name_lenght",
            "product_description_lenght",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ),
        key=("product_id",),
        required=("product_id",),
        integers=(
            "product_name_lenght",
            "product_description_lenght",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ),
    ),
    "sellers": CommerceSpec(
        columns=("seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"),
        key=("seller_id",),
        required=("seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"),
        postal_prefixes=("seller_zip_code_prefix",),
    ),
}


def get_commerce_spec(table: str) -> CommerceSpec:
    """Select one known table contract."""
    if table not in SPECS:
        raise ValueError(f"Unknown commerce table; choose one of {', '.join(SPECS)}.")
    return SPECS[table]


def validate_commerce_columns(table: str, columns: list[str] | None) -> list[str]:
    """Require every source field exactly once, permitting reordered headers."""
    expected = get_commerce_spec(table).columns
    if (
        columns is None
        or len(columns) != len(expected)
        or set(columns) != set(expected)
    ):
        raise ValueError(
            f"{table} CSV must contain each of {len(expected)} columns once."
        )
    return columns

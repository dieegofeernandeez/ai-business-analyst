CREATE SCHEMA IF NOT EXISTS staging;
DROP TABLE IF EXISTS staging.order_items;
CREATE TABLE staging.order_items (
    order_id VARCHAR NOT NULL,
    order_item_id INTEGER NOT NULL CHECK (order_item_id > 0),
    product_id VARCHAR NOT NULL,
    seller_id VARCHAR NOT NULL,
    shipping_limit_date TIMESTAMP NOT NULL,
    price DECIMAL(18, 2) NOT NULL CHECK (price >= 0),
    freight_value DECIMAL(18, 2) NOT NULL CHECK (freight_value >= 0),
    PRIMARY KEY (order_id, order_item_id)
);

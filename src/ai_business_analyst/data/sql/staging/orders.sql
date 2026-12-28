-- Replace only the orders snapshot. The caller owns the surrounding transaction.
CREATE SCHEMA IF NOT EXISTS staging;

DROP TABLE IF EXISTS staging.orders;

CREATE TABLE staging.orders (
    order_id VARCHAR PRIMARY KEY,
    customer_id VARCHAR NOT NULL,
    order_status VARCHAR NOT NULL,
    order_purchase_timestamp TIMESTAMP NOT NULL,
    order_approved_at TIMESTAMP,
    order_delivered_carrier_date TIMESTAMP,
    order_delivered_customer_date TIMESTAMP,
    order_estimated_delivery_date TIMESTAMP NOT NULL
);

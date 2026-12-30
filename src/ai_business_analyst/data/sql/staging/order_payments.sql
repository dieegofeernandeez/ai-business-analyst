CREATE SCHEMA IF NOT EXISTS staging;
DROP TABLE IF EXISTS staging.order_payments;
CREATE TABLE staging.order_payments (
    order_id VARCHAR NOT NULL,
    payment_sequential INTEGER NOT NULL CHECK (payment_sequential > 0),
    payment_type VARCHAR NOT NULL,
    payment_installments INTEGER NOT NULL CHECK (payment_installments >= 0),
    payment_value DECIMAL(18,2) NOT NULL CHECK (payment_value >= 0),
    PRIMARY KEY (order_id, payment_sequential)
);

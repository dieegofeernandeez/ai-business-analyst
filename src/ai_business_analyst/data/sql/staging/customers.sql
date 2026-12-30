-- Replace only the customer snapshot inside the caller's transaction.
CREATE SCHEMA IF NOT EXISTS staging;

DROP TABLE IF EXISTS staging.customers;

CREATE TABLE staging.customers (
    customer_id VARCHAR PRIMARY KEY,
    customer_unique_id VARCHAR NOT NULL,
    customer_zip_code_prefix VARCHAR NOT NULL
        CHECK (regexp_full_match(customer_zip_code_prefix, '[0-9]{5}')),
    customer_city VARCHAR NOT NULL,
    customer_state VARCHAR NOT NULL
);

CREATE SCHEMA IF NOT EXISTS staging;
DROP TABLE IF EXISTS staging.sellers;
CREATE TABLE staging.sellers (
    seller_id VARCHAR PRIMARY KEY,
    seller_zip_code_prefix VARCHAR NOT NULL
        CHECK (regexp_full_match(seller_zip_code_prefix, '[0-9]{5}')),
    seller_city VARCHAR NOT NULL,
    seller_state VARCHAR NOT NULL
);

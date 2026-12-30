CREATE SCHEMA IF NOT EXISTS staging;
DROP TABLE IF EXISTS staging.products;
CREATE TABLE staging.products (
    product_id VARCHAR PRIMARY KEY,
    product_category_name VARCHAR,
    product_name_lenght INTEGER CHECK (product_name_lenght >= 0),
    product_description_lenght INTEGER CHECK (product_description_lenght >= 0),
    product_photos_qty INTEGER CHECK (product_photos_qty >= 0),
    product_weight_g INTEGER CHECK (product_weight_g >= 0),
    product_length_cm INTEGER CHECK (product_length_cm >= 0),
    product_height_cm INTEGER CHECK (product_height_cm >= 0),
    product_width_cm INTEGER CHECK (product_width_cm >= 0)
);

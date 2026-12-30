-- One row per order. Missing amounts remain NULL, including missing payments.
WITH item_totals AS (
    SELECT order_id, COUNT(*) AS item_count,
        SUM(price) AS item_value, SUM(freight_value) AS freight_value
    FROM staging.order_items GROUP BY order_id
), payment_totals AS (
    SELECT order_id, COUNT(*) AS payment_record_count,
        SUM(payment_value) AS payment_value
    FROM staging.order_payments GROUP BY order_id
), amounts AS (
    SELECT o.order_id, o.order_status,
        CAST(date_trunc('month', o.order_purchase_timestamp) AS DATE) AS purchase_month,
        COALESCE(i.item_count, 0) AS item_count,
        COALESCE(p.payment_record_count, 0) AS payment_record_count,
        i.item_value, i.freight_value, p.payment_value,
        p.payment_value - (i.item_value + i.freight_value)
            AS payment_minus_items_and_freight
    FROM staging.orders o
    LEFT JOIN item_totals i ON o.order_id = i.order_id
    LEFT JOIN payment_totals p ON o.order_id = p.order_id
)
SELECT *, CASE
    WHEN item_count = 0 AND payment_record_count = 0 THEN 'missing_items_and_payments'
    WHEN item_count = 0 THEN 'missing_items'
    WHEN payment_record_count = 0 THEN 'missing_payments'
    WHEN payment_minus_items_and_freight = 0 THEN 'matched'
    ELSE 'different'
END AS comparison_status
FROM amounts
ORDER BY order_id;

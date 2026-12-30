-- A zero-valued payment is present and must not count as missing.
SELECT o.order_status, COUNT(*) AS order_count
FROM staging.orders o
WHERE NOT EXISTS (
    SELECT 1 FROM staging.order_payments p WHERE p.order_id = o.order_id
)
GROUP BY o.order_status ORDER BY o.order_status;

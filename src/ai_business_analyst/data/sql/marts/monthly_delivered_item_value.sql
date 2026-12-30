-- Merchandise value only: delivered-status orders, purchase month, no freight.
SELECT
    CAST(date_trunc('month', orders.order_purchase_timestamp) AS DATE) AS purchase_month,
    COUNT(DISTINCT orders.order_id) AS order_count,
    COUNT(*) AS item_count,
    SUM(items.price) AS item_value
FROM staging.orders AS orders
JOIN staging.order_items AS items ON orders.order_id = items.order_id
WHERE orders.order_status = 'delivered'
GROUP BY purchase_month
ORDER BY purchase_month;

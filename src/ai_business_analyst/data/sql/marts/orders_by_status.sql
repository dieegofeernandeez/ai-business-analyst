SELECT order_status, COUNT(*) AS order_count
FROM staging.orders GROUP BY order_status ORDER BY order_status;

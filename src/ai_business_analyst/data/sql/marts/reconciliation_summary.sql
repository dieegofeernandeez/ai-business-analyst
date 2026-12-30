SELECT comparison_status, COUNT(*) AS order_count,
    SUM(item_count) AS item_count, SUM(payment_record_count) AS payment_record_count,
    SUM(item_value) AS item_value, SUM(freight_value) AS freight_value,
    SUM(payment_value) AS payment_value,
    SUM(payment_minus_items_and_freight) AS payment_minus_items_and_freight
FROM order_financials
GROUP BY comparison_status
ORDER BY comparison_status;

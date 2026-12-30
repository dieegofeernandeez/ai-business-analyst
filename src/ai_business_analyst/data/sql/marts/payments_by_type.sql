-- All statuses. One amount per payment record, independent of installments.
SELECT payment_type, COUNT(*) AS payment_record_count,
    COUNT(DISTINCT order_id) AS order_count, SUM(payment_value) AS payment_value
FROM staging.order_payments GROUP BY payment_type ORDER BY payment_type;

# Recorded amounts: per-order aggregation and reconciliation

## Definition and grain

Question: **How do recorded payments compare with item prices plus freight for
each order?** This diagnostic covers all source order statuses. It is not the
delivered-only monthly merchandise metric, net profit, or a settlement audit.

First aggregate each child table independently by `order_id`:

- Items: count rows, sum `price`, and sum `freight_value`.
- Payments: count rows and sum `payment_value` once per record, without multiplying
  by installments.

Left join those aggregates to orders. The output grain is exactly one row per
order, retaining orders without items or payments. The comparison is:

```text
payment_minus_items_and_freight = payment_value - (item_value + freight_value)
```

Amounts are exact Decimal values. Counts of absent child rows are known zeros;
their missing monetary totals remain NULL. A recorded zero payment stays zero.
The difference stays NULL whenever either monetary side is unavailable.

| Comparison status | Rule |
| --- | --- |
| `matched` | Both sides exist and their exact difference is zero |
| `different` | Both sides exist and their difference is nonzero, including a cent |
| `missing_items` | Payment records exist, but no item records |
| `missing_payments` | Item records exist, but no payment records |
| `missing_items_and_payments` | Neither child table has records for the order |

Missing categories are omitted from the grouped output when no order belongs to
them. No tolerance, rounding adjustment, imputation, or automatic source correction
is applied. A difference does not establish a refund, fee, data error, or fraud.

## Why aggregate before joining?

The synthetic matching order has two item rows with prices 0.10 and 0.20 and
freight 1.00 and 2.00. Two payment rows record 1.10 and 2.20. Both sides total 3.30.
A direct item/payment join would produce four rows. The independent aggregates
produce one row per side, so the subsequent join retains exact totals.

The query resource is
[order_financials.sql](../src/ai_business_analyst/data/sql/marts/order_financials.sql).
The grouped query is composed from that same definition and
[reconciliation_summary.sql](../src/ai_business_analyst/data/sql/marts/reconciliation_summary.sql).
These are fixed packaged queries, not physical mart tables or arbitrary-SQL tools.

## Run the comparison

```bash
./.tools/bin/uv run --locked python -m ai_business_analyst.analysis.reconciliation
```

This opens the existing warehouse read-only and prints aggregate JSON without
order identifiers. Use `--database PATH` for another warehouse. The Python
`order_financials(database_path)` function returns typed per-order records for
trusted analysis; it is intended for the current static dataset, not unbounded
production result streaming.

Grouped sums represent only known amounts. For example, the missing-payments
group retains its known item/freight totals but has NULL payment and difference
totals. An aggregate difference is a net sum: positive and negative differences
may offset, so inspect its order count as well.

## Real snapshot observations

| Category | Orders |
| --- | ---: |
| `matched` | 98,089 |
| `different` | 576 |
| `missing_items` | 775 |
| `missing_payments` | 1 |

These counts sum to 99,441. No source order lacks both sides. The missing-payments
order has delivered status and known item value 134.97 plus freight 8.49; its
payment value is unavailable. The 576 different orders have a net difference of
2,870.39 in source monetary units; no causal explanation is inferred.

The [saved summary](data/order-reconciliation-summary.json) includes cohort counts
and exact known amounts. All 99,441 per-order outputs and all grouped results were
independently reconciled with standard-library CSV parsing and Decimal arithmetic.
The six-case synthetic dataset tests both missing sides, each single missing
side, a true zero payment, exact agreement with two-by-two child rows, and a
one-cent difference. Read-only behavior is checked against unchanged test database
bytes. See [validation evidence](data/data-foundation-validation.json).

# First metric: monthly delivered merchandise value

## Business definition

Question: **What was the total item value of delivered orders, grouped by the
month of purchase?**

| Property | Definition |
| --- | --- |
| Formula | `SUM(order_items.price)` |
| Eligibility | Parent order has `order_status = 'delivered'` and has item rows |
| Time basis | Month of `order_purchase_timestamp`, using source naive timestamps |
| Output grain | One row per purchase month with eligible items |
| Monetary units | Source monetary units; no currency field or FX conversion |
| Exclusions | Freight, other order statuses, payments, costs, refunds, and fees |
| Counts | Distinct eligible order IDs and eligible item rows per month |

This measures merchandise value recorded for orders whose snapshot status is
delivered. It does not establish profit, marketplace commission, cash collected,
or recognized accounting revenue. The dataset does not supply costs or a complete
refund and fee ledger for those conclusions. No currency conversion is inferred.

Purchase month answers when these delivered orders were placed. Delivery month
would answer a different question. A missing delivery date does not exclude an
otherwise eligible delivered-status order because this metric uses purchase time
and status, not delivery duration. Source chronology anomalies remain preserved.

Months without eligible items are omitted, not filled with zero. Partial months
and the historical observation window are not adjusted. The snapshot's delivered
status does not reconstruct what the status was at each historical month-end.

## Why grain matters

An order can contain multiple item rows. Therefore `COUNT(*)` after the join
counts items, while `COUNT(DISTINCT order_id)` counts orders. In the synthetic
fixture one delivered order has prices `0.10` and `0.20`: the result is one order,
two items, and exact item value `0.30`. Its freight and the canceled order's
`99.99` item are excluded.

The query joins only orders and items. A missing product category does not remove
a purchased item. Joining payments directly could multiply rows because both
items and payments can have multiple records per order. Payments ingestion and
its aggregation contract are outside this increment.

The inner join excludes orders with no items; it does not invent an amount for
them. The real snapshot has 775 orders without items and zero delivered orders
without items. That eligibility coverage was checked separately from the query.

## Implementation and use

The formula lives in packaged
`src/ai_business_analyst/data/sql/marts/monthly_delivered_item_value.sql`.
`analysis.metrics.monthly_delivered_item_value` executes this fixed trusted SQL
using a read-only DuckDB connection and returns typed Pydantic records. The
`marts` directory currently holds a query resource; no physical mart table,
arbitrary-SQL endpoint, or LLM execution policy is implemented.

From the repository root after loading the five snapshots:

```bash
./.tools/bin/uv run --locked python -m ai_business_analyst.analysis.metrics
```

To select another warehouse:

```bash
./.tools/bin/uv run --locked python -m ai_business_analyst.analysis.metrics \
  --database data/warehouse/ai_business_analyst.duckdb
```

The command prints JSON with `purchase_month`, `order_count`, `item_count`, and
`item_value`, ordered chronologically. Dates use ISO text and exact decimal
amounts are JSON strings, for example `"0.30"`. No eligible rows produces an empty
list; it is not evidence that business activity was zero.

## Observed results and reconciliation

The [saved monthly result](data/monthly-delivered-item-value.json) contains 23
represented purchase months, from September 2016 through August 2018. It totals:

- 96,478 distinct delivered orders.
- 110,197 item rows.
- 13,221,498.11 in source monetary units, excluding freight.

These are aggregate observations of the acquired version-2 snapshot. They are
not a forecast or a complete accounting report. All-status item value is
13,591,643.70 and all-status freight is 2,251,909.54; neither is this metric's
delivered-only item total.

Synthetic tests assert the hand-calculated totals, date grouping, exact decimal
serialization, category independence, and unchanged database bytes after the
read-only query. For the real snapshot, a separate standard-library CSV loop
groups delivered orders by purchase month and sums `Decimal` prices. Each month's
amount, order count, and item count agrees with SQL. See the
[validation record](data/commerce-load-validation.json) and
[commerce ingestion walkthrough](commerce-ingestion.md).

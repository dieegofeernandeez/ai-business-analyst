# Typed payment ingestion

## Purpose and contract

Payments completes the six-table initial Data Foundation scope. The source
[profile](payments-profiling.md) established unique `(order_id,
payment_sequential)` keys, exact cents, nine zero amounts, and two zero-installment
records. The loader preserves these observations without treating them as blanks.

| Field | Implemented DuckDB contract |
| --- | --- |
| `order_id` | Required VARCHAR, part of primary key, checked reference to orders |
| `payment_sequential` | Required positive INTEGER, part of primary key |
| `payment_type` | Required VARCHAR; preserve labels, including `not_defined` |
| `payment_installments` | Required nonnegative INTEGER; zero is retained |
| `payment_value` | Required nonnegative DECIMAL(18,2); zero is retained |

All five fields must be present exactly once in the CSV header, in any order.
Blanks become NULL and fail required-field constraints. Integer-valued decimal
text is accepted for integer fields. Extra monetary fractional digits,
fractional integers, nonfinite values, and out-of-range values fail before commit.
Numeric text rules are shared with commerce ingestion; original bytes are retained.

## Run a payment load

Orders must already exist. From the repository root:

```bash
./.tools/bin/uv run --locked python -m ai_business_analyst.data.load_payments \
  data/raw/olist_order_payments_dataset.csv
```

Use `--database PATH` to select another warehouse. The loader reads text through
the shared strict CSV reader, materializes it once, checks numeric formats, and
replaces only `staging.order_payments` inside one transaction. Invalid input,
duplicates, empty sources, or unmatched order references roll back the replacement.
Other tables remain intact. Missing orders prevents the initial payment load.

Every loader now checks five available reference edges. The new
`payments_orders` result is false when an endpoint is absent during bootstrap,
and true after a completed successful check. Orphans raise an error. Existing
orders/customer result fields remain stable; commerce/payment results expose
the complete reference status dictionary. Reloading orders cannot remove a
parent referenced by payments, including an order with no item rows.

Unused parent orders are allowed: one delivered source order has no payment row.
Ingestion does not invent a zero payment or reject the entire source for that gap.
These are ingestion-time checks, not permanent foreign keys. Supported loads are
sequential for the same static source version; coordinated version upgrades and
concurrent ingestion are separate work.

## Evidence and tests

The [foundation validation record](data/data-foundation-validation.json) confirms
103,886 loaded payment rows, comparison of every payment value with independently
parsed CSV fields, preservation of the prior five snapshots, and repeatability
through all six loader paths. A fresh complete rebuild has identical typed values.

The [integration tests](../tests/integration/test_data_foundation.py) use synthetic
sources to check typed keys, zeros, unknown method labels, strict numbers, nulls,
rollback, parent reload protection, source-path protection, malformed sources,
BOMs/reordered headers, CLI use, and complete reconstruction.

Continue with [order reconciliation](order-reconciliation.md) and the
[Data Foundation checkpoint](data-foundation.md).

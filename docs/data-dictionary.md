# Data dictionary: observed source files and orders

## Inspection scope

Observed on 2026-12-28 from the original CSVs acquired with an explicit request for
Olist dataset version 2. Source metadata still matched the recorded reference,
version, license, and total listed bytes before acquisition.

See [source discovery](data-source.md), the
[acquisition manifest](data/olist-acquisition.json), and the
[aggregate orders profile](data/orders-profile.json).

All nine files were decoded with `utf-8-sig`, inspected with Python's CSV parser,
and checked for consistent field counts. Only
`product_category_name_translation.csv` has a UTF-8 BOM; the decoder removes that
marker from the header while also accepting the eight files without a BOM.
Counts below are logical CSV records excluding headers, not physical line counts;
quoted review text can contain embedded line breaks.

Orders currently has the reusable profiling and ingestion workflow. Read-only
cross-file exploration has also checked selected keys and relationships for the
dataset walkthrough; repeatable validation and ingestion for other tables remain
subsequent work.

## Observed inventory

| File | Records | Columns |
| --- | ---: | ---: |
| `olist_customers_dataset.csv` | 99,441 | 5 |
| `olist_geolocation_dataset.csv` | 1,000,163 | 5 |
| `olist_order_items_dataset.csv` | 112,650 | 7 |
| `olist_order_payments_dataset.csv` | 103,886 | 5 |
| `olist_order_reviews_dataset.csv` | 99,224 | 7 |
| `olist_orders_dataset.csv` | 99,441 | 8 |
| `olist_products_dataset.csv` | 32,951 | 9 |
| `olist_sellers_dataset.csv` | 3,095 | 4 |
| `product_category_name_translation.csv` | 71 | 2 |

The acquisition manifest also records each file's exact headers, byte size, and
local SHA-256 digest. The digests identify the bytes inspected; they are not a
comparison against publisher-provided SHA-256 values.

## Orders grain and candidate keys

`olist_orders_dataset.csv` has 99,441 rows and 99,441 distinct, nonblank `order_id`
values, supporting a grain of one row per order in this acquired version.

`customer_id` is also nonblank and unique within this file. That observation does
not establish that every row represents a different person. Cross-file exploration
found 96,096 distinct `customer_unique_id` values in the customer file and matched
all orders' `customer_id` values to customer records. These are source-level
observations; repeat-purchase metric eligibility and repeatable customer validation
are still to be implemented. The warehouse does not yet contain a customer table
or enforce a customer foreign key.

## Orders columns and implemented database types

The following types are implemented in `staging.orders` in the local warehouse.
Identifier values remain strings and preserve leading zeroes. See
[typed ingestion](orders-ingestion.md) for the load policy and transaction behavior.

| Column | DuckDB type | Blank cells | Notes |
| --- | --- | ---: | --- |
| `order_id` | `VARCHAR PRIMARY KEY` | 0 | Unique in this file; primary key enforced in the warehouse. |
| `customer_id` | `VARCHAR NOT NULL` | 0 | Source linkage explored; database foreign key not yet implemented. |
| `order_status` | `VARCHAR NOT NULL` | 0 | Preserve source labels; observed values are listed below. |
| `order_purchase_timestamp` | `TIMESTAMP NOT NULL` | 0 | Date and time of purchase. |
| `order_approved_at` | nullable `TIMESTAMP` | 160 | Approval timestamp; missing values are preserved. |
| `order_delivered_carrier_date` | nullable `TIMESTAMP` | 1,783 | Recorded carrier handoff timestamp. |
| `order_delivered_customer_date` | nullable `TIMESTAMP` | 2,965 | Recorded customer delivery timestamp. |
| `order_estimated_delivery_date` | `TIMESTAMP NOT NULL` | 0 | Preserve the source timestamp rather than truncate it to a date. |

Every nonblank timestamp parsed with `%Y-%m-%d %H:%M:%S`; no nonblank parsing
failures were observed. These source values do not carry a timezone offset.
The inspection treats them as naive datetimes and does not infer a timezone or
convert them to UTC.

The observed purchase timestamp range is 2016-09-04 21:15:19 through
2018-10-17 17:30:18. This is a historical dataset, not a live business feed.

## Observed statuses

| Status | Orders |
| --- | ---: |
| `approved` | 2 |
| `canceled` | 625 |
| `created` | 5 |
| `delivered` | 96,478 |
| `invoiced` | 314 |
| `processing` | 301 |
| `shipped` | 1,107 |
| `unavailable` | 609 |

These counts reconcile to 99,441. They describe this version; they are not a claim
that future source versions cannot introduce other labels.

## Data quality findings

| Check | Orders flagged |
| --- | ---: |
| Approval before purchase | 0 |
| Carrier handoff before purchase | 166 |
| Customer delivery before purchase | 0 |
| Customer delivery before carrier handoff | 23 |
| Estimated delivery before purchase | 0 |
| Delivered status without a valid approval timestamp | 14 |
| Delivered status without a valid carrier handoff timestamp | 2 |
| Delivered status without a valid customer delivery timestamp | 8 |

Chronology comparisons use only pairs of valid, nonblank timestamps. Delivered
date checks flag both missing and invalid values; in this source all nonblank
timestamps parsed successfully. Flags can overlap, so adding them does not give
the number of distinct affected orders.

The typed load preserves these records and nullable fields. Strict
chronological database constraints would reject observed source records. Whether
a flagged row is eligible for a metric must be decided and documented with that
metric, rather than silently deleting it from the source load.

For example, a delivery-duration metric needs valid timestamps in the intended
order. A missing delivery date must not become a duration of zero days. Financial
metrics require the items or payments files; the orders file has no amount field.

## Reproduce the orders profile

From the repository root, after acquiring the original CSV:

```bash
./.tools/bin/uv run --locked python -m ai_business_analyst.data.profile_orders \
  data/raw/olist_orders_dataset.csv
```

The command prints aggregate JSON and does not modify the source or create a
database. Compare it with `docs/data/orders-profile.json`. Re-running it on the
same original file produces the same report.

To run the synthetic profiling tests:

```bash
./.tools/bin/uv run --locked pytest tests/unit/test_profile_orders.py -v
```

The profiler treats empty and whitespace-only cells as nulls, preserves nonblank
identifier strings, reports invalid dates and duplicate identifiers, and rejects
unexpected headers or record widths. It requires the eight known column names
exactly once, in any order. Reports contain aggregate counts and timestamp ranges,
not individual source records or identifiers.

## Next increment

The typed orders snapshot is complete. Next, turn customer and item relationship
exploration into repeatable validation and ingestion before extending the
warehouse. No business metric is established by this orders-only profile or load.

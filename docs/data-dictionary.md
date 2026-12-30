# Data dictionary: observed sources and implemented warehouse contracts

## Inspection scope

Observed on 2026-12-28 from the original CSVs acquired with an explicit request for
Olist dataset version 2. Source metadata still matched the recorded reference,
version, license, and total listed bytes before acquisition.

Customer contract and profiling observations were added on 2026-12-29 from the
same original file, with its digest checked against the acquisition manifest.

See [source discovery](data-source.md), the
[acquisition manifest](data/olist-acquisition.json), and the
[aggregate orders profile](data/orders-profile.json).

All nine files were decoded with `utf-8-sig`, inspected with Python's CSV parser,
and checked for consistent field counts. Only
`product_category_name_translation.csv` has a UTF-8 BOM; the decoder removes that
marker from the header while also accepting the eight files without a BOM.
Counts below are logical CSV records excluding headers, not physical line counts;
quoted review text can contain embedded line breaks.

Orders has a reusable profiler and typed loader. Customers now has a source
contract, profiler, and typed loader. Orders-to-customer coverage is checked before
commit in both reload paths when both tables exist. Products, sellers, and items
now have typed loaders and repeatable reference checks. Payments also has a
profiler and typed loader. The warehouse contains six tables with five checked
reference edges. Reviews, geolocation, and category translations remain outside
the implemented warehouse.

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
observations; repeat-purchase metric eligibility remains to be defined. The
warehouse now contains customers and checks references within both loaders,
without a permanent customer foreign-key constraint.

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

## Customer source profile and candidate key

The dedicated customer profiler observed 99,441 records and no blank cells in any
of the five columns. `customer_id` has 99,441 distinct values and no repeats.
`customer_unique_id` has 96,096 distinct values, with 2,997 logical identifiers
associated with multiple source records. A repeated logical identifier is not a
duplicate-record error or a confirmed repeat-purchase metric.

See [customer profiling](customers-profiling.md) and its
[aggregate report](data/customers-profile.json). The typed customer table is now
loaded; see [customer ingestion](customers-ingestion.md).

## Customer columns and implemented database types

| Column | DuckDB type | Blank cells | Notes |
| --- | --- | ---: | --- |
| `customer_id` | `VARCHAR PRIMARY KEY` | 0 | Enforced record key; join field from orders. |
| `customer_unique_id` | `VARCHAR NOT NULL` | 0 | Logical customer grouping; repetition is allowed. |
| `customer_zip_code_prefix` | `VARCHAR NOT NULL` | 0 | CHECK enforces five ASCII digits; leading zeroes are retained. |
| `customer_city` | `VARCHAR NOT NULL` | 0 | Preserve source spelling and accents. |
| `customer_state` | `VARCHAR NOT NULL` | 0 | Preserve the source label; no closed enumeration is enforced by profiling. |

All prefixes match `[0-9]{5}`. There are 23,995 records with valid prefixes starting
with zero, not 23,995 distinct postal areas. Empty prefixes are counted separately
from invalid nonblank values. The format check does not validate a postal registry
or a geolocation match.

The source contains 4,119 distinct city-name strings and 27 state labels. These
are raw string counts, without spelling normalization or geographic entity
resolution. Original bytes remain unchanged.

## Products, sellers, and items

Profiled and loaded on 2026-12-30 from the same acquired source bytes. See
[commerce ingestion](commerce-ingestion.md) for commands, numeric format rules,
transactions, and reference policy.

| Table / column | Implemented DuckDB type | Observed policy or finding |
| --- | --- | --- |
| Products: `product_id` | `VARCHAR PRIMARY KEY` | 32,951 unique nonblank values |
| `product_category_name` | Nullable `VARCHAR` | 610 NULLs; Portuguese source labels |
| `product_name_lenght`, `product_description_lenght`, `product_photos_qty` | Nullable nonnegative `INTEGER` | 610 NULLs each; source spelling retained |
| `product_weight_g`, `product_length_cm`, `product_height_cm`, `product_width_cm` | Nullable nonnegative `INTEGER` | Two NULLs each; integral source decimals converted exactly; zero weight retained |
| Sellers: `seller_id` | `VARCHAR PRIMARY KEY` | 3,095 unique nonblank values |
| `seller_zip_code_prefix` | `VARCHAR NOT NULL`, five-ASCII-digit CHECK | Leading zeroes retained; no invalid nonblank formats |
| `seller_city`, `seller_state` | `VARCHAR NOT NULL` | Source text retained; no missing values |
| Items: `order_id` | `VARCHAR NOT NULL`, part of composite PK | Reference to orders |
| `order_item_id` | Positive `INTEGER`, part of composite PK | Position within order; observed 1–21 |
| `product_id`, `seller_id` | `VARCHAR NOT NULL` | References to products and sellers |
| `shipping_limit_date` | `TIMESTAMP NOT NULL` | Naive source timestamp; no nonblank parse failures |
| `price` | Nonnegative `DECIMAL(18,2) NOT NULL` | Observed 0.85–6,735.00; at most two fractional digits |
| `freight_value` | Nonnegative `DECIMAL(18,2) NOT NULL` | Observed 0.00–409.68; at most two fractional digits |

Items has 112,650 unique `(order_id, order_item_id)` keys and no blank cells.
Its IDs are preserved strings except the item position. Required parent tables
must exist before item loading. All available reference edges are checked within
every loader's transaction; there are no permanent database foreign keys.

The item-to-orders/products/sellers join retains all 112,650 item rows without
fan-out. There are 775 orders without items, none delivered in this snapshot.
Missing product categories do not remove items from the first monetary metric.
See [metric definitions](metrics.md) for date basis, status eligibility, units,
and exclusions. Payments is now loaded; refund/cost accounting remains outside
the available schema.


## Payments: observed findings and implemented contract

The original file contains 103,886 records for 99,440 distinct orders, with no
blank cells. All `(order_id, payment_sequential)` combinations are unique. There
are 2,961 orders with multiple payment records and a maximum of 29 rows per order.
The 4,446 rows beyond the first per order are not duplicate composite keys.

| Field | Observed findings | Implemented storage contract |
| --- | --- | --- |
| `order_id` | Nonblank text; every value matches an original order | Required VARCHAR with ingestion-time reference check |
| `payment_sequential` | Integral 1–29; part of candidate key | Positive INTEGER combined with order ID |
| `payment_type` | Five labels, including three `not_defined` records | Required VARCHAR preserving source labels |
| `payment_installments` | Integral 0–24; two zero values | Nonnegative INTEGER preserving zero, with explicit quality reporting |
| `payment_value` | 0.00–13,664.08; nine zero values; at most two decimal places | Nonnegative DECIMAL(18,2) preserving exact cents |

Installments describes a field on a payment row; it does not expand that row
into multiple payment records. The all-record payment total is 16,008,872.12 in
source monetary units. It is not the delivered-only merchandise metric.

A read-only source comparison found one delivered order without any payment
record. Absence must not become an observed zero payment. The profiler reports
quality and cardinalities without opening the warehouse. The separate loader now
creates staging.order_payments and checks parent references before commit. See
[payment ingestion](payments-ingestion.md) and
[per-order reconciliation](order-reconciliation.md),
[payment profiling](payments-profiling.md), its [profile](data/payments-profile.json),
and [independent validation](data/payments-profile-validation.json).

# Items, products, and sellers: profiling and ingestion

## Purpose and grain

Orders answers when a purchase happened and its status. Items adds what was
purchased, its seller, and its price. Products and sellers provide the catalog
records referenced by each item. These five tables now support a checked
merchandise-value calculation without introducing an LLM or an interface.

| Table | Grain and key | Loaded records |
| --- | --- | ---: |
| `staging.products` | One product; `product_id` primary key | 32,951 |
| `staging.sellers` | One seller; `seller_id` primary key | 3,095 |
| `staging.order_items` | One item position within an order; composite primary key `(order_id, order_item_id)` | 112,650 |

`order_item_id` is an item position within its order, not a globally unique ID
or a quantity to sum. A product can appear in many orders and a single order can
have multiple items or sellers. Count item rows for this metric's item count.

## Inspect sources before loading

From the repository root, with the original CSVs acquired separately:

```bash
./.tools/bin/uv run --locked python -m ai_business_analyst.data.profile_commerce \
  products data/raw/olist_products_dataset.csv
./.tools/bin/uv run --locked python -m ai_business_analyst.data.profile_commerce \
  sellers data/raw/olist_sellers_dataset.csv
./.tools/bin/uv run --locked python -m ai_business_analyst.data.profile_commerce \
  order_items data/raw/olist_order_items_dataset.csv
```

The profiler reads the CSV without writing a database or changing source bytes.
It checks the header and record widths, counts nulls and typed-key duplicates,
and summarizes numeric formats, ranges, exact totals, and timestamps. Reports
contain aggregates, not individual identifiers. Optional blanks are counted
separately from invalid nonblank values; only valid values contribute to totals.

Saved evidence: [products](data/products-profile.json),
[sellers](data/sellers-profile.json), and [items](data/order-items-profile.json).
Their digests match the acquisition manifest. No invalid nonblank numeric values,
dates, postal prefixes, or duplicate keys were observed in these three files.

Products has 610 missing categories and 610 missing values in each of name
length, description length, and photo count. Weight and each dimension have two
missing values. These remain NULL. Some products have zero weight; the loader
preserves zero rather than treating it as missing or correcting it.

## Explicit storage contracts

| Fields | Type and policy |
| --- | --- |
| Item order, product, and seller IDs | Required `VARCHAR`; preserve source strings |
| `order_item_id` | Required positive `INTEGER`, combined with order ID as the key |
| `shipping_limit_date` | Required naive `TIMESTAMP`, parsed with `%Y-%m-%d %H:%M:%S` |
| `price`, `freight_value` | Required nonnegative `DECIMAL(18,2)` |
| Product ID | `VARCHAR PRIMARY KEY` |
| Product category | Nullable `VARCHAR`, original Portuguese labels |
| Seven product numeric metadata fields | Nullable nonnegative `INTEGER` |
| Seller ID | `VARCHAR PRIMARY KEY` |
| Seller postal prefix, city, state | Required `VARCHAR`; prefix must match five ASCII digits |

The original `product_name_lenght` and `product_description_lenght` spellings are
retained for source traceability. Integral metadata such as `100.0` becomes the
integer 100. Fractional values such as `100.5` fail instead of being rounded.

Money accepts nonnegative ordinary decimal text with at most two fractional
digits, within `DECIMAL(18,2)`'s range. Scientific notation, nonfinite values,
negative values, and `0.105` are rejected. Numeric format checks precede casts,
because a cast by itself could round a value. Positive signs and leading zeroes
are accepted; nonblank whitespace is preserved and can make a numeric value fail.
This is a fixed source contract, not a parser for arbitrary monetary formats.

DuckDB returns monetary aggregates as Python `Decimal`. The metric keeps these
values exact and Pydantic serializes them as JSON strings. Converting to a Pandas
DataFrame can produce floats, so exact monetary validation occurs before that
conversion.

## Load in dependency order

Load customers and orders using their existing commands first. Then run:

```bash
./.tools/bin/uv run --locked python -m ai_business_analyst.data.load_commerce \
  products data/raw/olist_products_dataset.csv
./.tools/bin/uv run --locked python -m ai_business_analyst.data.load_commerce \
  sellers data/raw/olist_sellers_dataset.csv
./.tools/bin/uv run --locked python -m ai_business_analyst.data.load_commerce \
  order_items data/raw/olist_order_items_dataset.csv
```

The default target is `data/warehouse/ai_business_analyst.duckdb`. Supply
`--database PATH` to use another warehouse. Items requires orders, products, and
sellers to exist before loading. Products and sellers can be bootstrapped
independently. The existing orders/customer bootstrap remains supported.

Each command replaces one snapshot in one transaction:

1. Validate the fixed source header and prevent source/target path collisions.
2. Read every field as text and normalize only empty or whitespace-only cells to
   NULL. Materialize the normalized input once for numeric checks and conversion.
3. Validate numeric formats, create the explicit schema, and insert typed values.
4. Reject empty sources, invalid types, missing required values, and key conflicts.
5. Check every relationship for which both endpoints exist, then commit. Roll
   back the replacement on failure, retaining the previously valid snapshots.

The `load_commerce` command accepts only three fixed table contracts. Column
names, SQL paths, and conversion rules come from application-owned definitions.
The shared loader avoids repeating the same conversion and transaction rules for
these related sources; each table still has an explicit packaged SQL schema.

## Reference checks on both sides

| Result key | Required match |
| --- | --- |
| `payments_orders` | Every payment record's order exists |
| `orders_customers` | Every order's customer exists |
| `items_orders` | Every item's order exists |
| `items_products` | Every item's product exists |
| `items_sellers` | Every item's seller exists |

`true` means the edge was checked and no orphan was found. `false` means an
endpoint table is absent during bootstrap; it does not mean a failed check was
accepted. An actual orphan raises an error and prevents commit.

Both existing loaders now check the entire available graph as well. For example,
reloading orders cannot delete a parent still referenced by an item. Products and
sellers have the same protection on reload. Existing orders/customer result
fields retain their meaning; commerce commands now return all five statuses, including payments/orders.

These are ingestion-time checks, not permanent foreign keys. Manual SQL writes
are outside this protection. The supported workflow is sequential ingestion of
the current static source; coordinated source-version changes and concurrent
ingestion need a separate design. Unused parent records are allowed.

## Verification

```bash
./.tools/bin/uv run --locked pytest \
  tests/unit/test_profile_commerce.py \
  tests/integration/test_load_commerce.py \
  tests/integration/test_metrics.py -v
```

Synthetic fixtures cover exact cents, nullable metadata, zero weight, typed
composite-key collisions, malformed values, orphan creation on child or parent
reload, bootstrap ordering, rollback, repeatability, reordered headers, UTF-8
BOMs, quoted paths, and CLI use outside the repository. No downloads or API keys
are required.

The [real-load record](data/commerce-load-validation.json) records source digest
checks, field-by-field typed comparison, preservation of orders/customers, and
equality after repeated loads. All four reference checks pass. Joining items to
all three parent tables retains exactly 112,650 item rows without fan-out.
There are 775 orders without items, none with delivered status in this snapshot.

Continue with the [first metric](metrics.md) and
[decision 0004](decisions/0004-commerce-snapshots-and-money.md).


The evidence above records the earlier commerce checkpoint. Payment ingestion
subsequently extended the graph to five edges; its deferred status is explicit
when payments is absent. See [payment ingestion](payments-ingestion.md) and
[complete foundation validation](data/data-foundation-validation.json).

# Typed orders ingestion

## Purpose and current result

The first warehouse increment loads the original orders CSV into
`staging.orders` in `data/warehouse/ai_business_analyst.duckdb`. Both the source
files and the generated database are ignored by Git.

The real load contains 99,441 orders. A second load reproduced every row and value.
Null counts, statuses, timestamp ranges, and chronology flags match the inspected
source. See [the load validation record](data/orders-load-validation.json).

`staging` is a database schema used to group typed, source-oriented tables. This
table preserves source records and anomalies; metric-specific eligibility rules
belong in later analytical transformations.

## Files and responsibilities

| File | Responsibility |
| --- | --- |
| `src/ai_business_analyst/data/orders_schema.py` | Shared source column names, timestamp format, and header validation. |
| `src/ai_business_analyst/data/sql/staging/orders.sql` | Explicit target types and constraints; replaces only `staging.orders`. |
| `src/ai_business_analyst/data/load_orders.py` | CSV reading, normalization, transaction management, and command-line entry point. |
| `tests/integration/test_load_orders.py` | Synthetic tests against actual temporary DuckDB databases. |

CSV preparation and path protection now live in shared `csv_ingestion.py`.
`relationships.py` checks for orders without a customer before commit when both
tables exist. See [customer ingestion](customers-ingestion.md) for the policy.

The profiler and loader share the CSV contract so their expected column names and
timestamp format cannot drift independently. No new dependency is required.

## Source validation and reading

The loader first reads the header with Python's CSV parser and `utf-8-sig` decoding.
All eight known columns must appear exactly once. Their order may differ.
Validation occurs before opening the warehouse. The source and database cannot
refer to the same file.

DuckDB then reads the source in bulk with:

- Explicit column names and `VARCHAR` types, using the observed header order.
- Automatic inference disabled, preserving identifiers such as `0001`.
- An explicit comma delimiter and double-quote quoting and escaping.
- Strict parsing, error skipping disabled, and missing-field padding disabled.

The native reader performs the bulk work; Python coordinates the operations.
The temporary `_incoming_orders` view is connection-local and is not retained in
the warehouse. Source paths and CSV values are passed through the reader API;
they are not interpolated into SQL.

## Normalization and target types

Empty and whitespace-only cells become SQL `NULL`. Nonblank text is kept as
written, including leading zeroes. The whitespace pattern also handles tabs and
Unicode separators consistently with the profiler's Python `str.strip()` check.

The target schema is:

```sql
CREATE TABLE staging.orders (
    order_id VARCHAR PRIMARY KEY,
    customer_id VARCHAR NOT NULL,
    order_status VARCHAR NOT NULL,
    order_purchase_timestamp TIMESTAMP NOT NULL,
    order_approved_at TIMESTAMP,
    order_delivered_carrier_date TIMESTAMP,
    order_delivered_customer_date TIMESTAMP,
    order_estimated_delivery_date TIMESTAMP NOT NULL
);
```

The insert names the target columns explicitly and converts the five timestamp
columns with `strptime` using `%Y-%m-%d %H:%M:%S`. A nonblank invalid date fails the
load, including in an optional column; it is not silently converted to `NULL`.
These are naive source timestamps, without an inferred timezone conversion.

DuckDB enforces row types, the primary key, and required fields. Pydantic validates
the load summary returned to the caller. The summary contains file/table metadata
and a row count, not individual order records.

`customer_id` is not constrained as unique or as a foreign key in this increment.
Its observed source uniqueness is not a permanent business rule, and the customer
table has not been loaded. Statuses remain strings, allowing future source labels.

## Full replacement, transactions, and repeatability

This static dataset uses a full snapshot replacement:

```text
BEGIN TRANSACTION
    Prepare the incoming source
    Create the staging schema if necessary
    Drop and recreate staging.orders with explicit constraints
    Insert every source record with explicit timestamp conversions
    Check that the resulting snapshot is not empty
    Validate customer references when the customer table exists
COMMIT
```

If an operation fails, the loader executes `ROLLBACK` and re-raises the error.
The drop, create, and insert are part of the same transaction. An existing valid
orders snapshot therefore survives duplicate keys, invalid dates, and other load
failures. Other tables are retained.

A header-only source is rejected to avoid erasing a valid snapshot accidentally.
On a first failed attempt, a database file can still exist, but no failed orders
snapshot is committed.

Idempotence here means that loading the same CSV again produces the same rows
and values. It does not mean that the physical database bytes must be identical.
A changed valid source replaces the entire previous orders snapshot.

The approach suits the current static source and single ingestion process. It is
not an incremental merge or a concurrent-writer design. Future dependent foreign
keys and incremental sources will require revisiting the replacement strategy.

## Preserved data quality findings

The real typed table retains the source's:

- 160 missing approval timestamps.
- 1,783 missing carrier handoff timestamps.
- 2,965 missing customer delivery timestamps.
- 166 carrier handoffs recorded before purchase.
- 23 customer deliveries recorded before carrier handoff.
- Eight delivered orders without a valid customer delivery timestamp.

No chronological `CHECK` constraint deletes or rejects these source records.
The raw files remain unchanged. The typed snapshot normalizes blanks and parses
dates, while later metric definitions must decide how anomalies affect analysis.

## Run the load

From the repository root, with the original CSV available:

```bash
./.tools/bin/uv run --locked python -m ai_business_analyst.data.load_orders \
  data/raw/olist_orders_dataset.csv \
  --database data/warehouse/ai_business_analyst.duckdb
```

The command replaces only `staging.orders`. It creates parent directories when
needed and prints this summary after a successful commit:

```json
{
  "source_file": "olist_orders_dataset.csv",
  "database_path": "data/warehouse/ai_business_analyst.duckdb",
  "table_name": "staging.orders",
  "row_count": 99441,
  "customer_references_checked": true
}
```

If customers has not been loaded yet, this flag is false: the reference check is
deferred. Once both tables exist, a successful load checks references before commit.

## Inspect the warehouse in read-only mode

The installed Python package is sufficient; a separate DuckDB CLI is not required.

```bash
./.tools/bin/uv run --locked python - <<'PY'
import duckdb

with duckdb.connect(
    "data/warehouse/ai_business_analyst.duckdb", read_only=True
) as connection:
    print(connection.execute(
        "SELECT COUNT(*) AS order_count FROM staging.orders"
    ).df().to_string(index=False))
    print(connection.execute("""
        SELECT order_status, COUNT(*) AS order_count
        FROM staging.orders
        GROUP BY order_status
        ORDER BY order_count DESC
    """).df().to_string(index=False))
PY
```

Run ingestion separately from persistent application connections. The future
application query executor will open the built warehouse with its own read-only
policy; that executor is outside this increment.

## Validation

```bash
./.tools/bin/uv run --locked pytest tests/integration/test_load_orders.py -v
./.tools/bin/uv run --locked pytest
```

The 27 new integration cases check actual types and constraints, repeatability,
changed-source replacement, rollback, preservation of unrelated tables, optional
nulls, chronology anomalies, unknown statuses, reordered headers, BOM handling,
quoted source paths, malformed records, and command execution outside the repo.
They use only synthetic fixtures and temporary databases.

The full suite now has 105 passing cases. Real-data validation additionally compared
both loaded snapshots row by row, reconciled the table against the source profile,
and checked that the original file's digest was unchanged. Package validation
checked that the SQL resource ships with the wheel and works after installation
outside the repository. That check reused the existing locked runtime dependencies
without processing editable-source paths or resolving new packages from the network.

The saved real-data validation record is a point-in-time result for the inspected
original. The loader itself prints a summary; it does not rewrite documentation
artifacts automatically when invoked with a different source.

## Extension: item and catalog references

The commerce increment extends the shared check to every available relationship:
orders/customers and items/orders/products/sellers. The checks run inside this
loader's transaction too, so a parent reload cannot orphan existing items. The
original orders/customer result field remains unchanged. See
[commerce ingestion](commerce-ingestion.md) and
[decision 0004](decisions/0004-commerce-snapshots-and-money.md) for the full policy.

# Customer ingestion and order references

## Result and scope

The local warehouse now contains 99,441 rows in both `staging.customers` and
`staging.orders`. Every order matches one customer record, producing 99,441 joined
rows with zero orphan orders. See the
[real-data validation record](data/customers-load-validation.json).

Both loaders use full snapshot replacement inside one transaction. Raw CSVs and
the generated database remain ignored by Git. No other dataset table is loaded
by this increment.

## Components and types

- `load_customers.py` coordinates the customer load and returns its committed result.
- `sql/staging/customers.sql` defines five VARCHAR columns, a customer record primary
  key, required values, and a five-ASCII-digit postal-prefix CHECK.
- `csv_ingestion.py` shares explicit text reading, blank normalization, and source
  path protection with the orders loader.
- `relationships.py` checks order references in either loader before commit.

`customer_unique_id` may repeat. Prefixes retain leading zeroes, and city and state
labels retain their source spelling. Prefix format validity does not establish a
postal-registry or geolocation match. See the [data dictionary](data-dictionary.md).

## Transaction and reference check

```text
BEGIN TRANSACTION
    Prepare the normalized incoming CSV
    Replace the target table with its explicit schema
    Insert records and reject an empty snapshot
    Check order-to-customer references when both tables exist
COMMIT
```

The reference check runs on the same connection and transaction as the load:

```sql
SELECT COUNT(*)
FROM staging.orders AS orders
LEFT JOIN staging.customers AS customers
    ON orders.customer_id = customers.customer_id
WHERE customers.customer_id IS NULL;
```

If the count is positive, a ValueError reports the number of unmatched order rows
without revealing their identifiers. The loader rolls back the replacement.
Thus removing a referenced customer or introducing an unknown customer in orders
retains the previous snapshots. Unreferenced customers are allowed.

The first table can be loaded in either order. If the other table does not exist,
the result explicitly reports the check as deferred:

- Customers result: `order_references_checked: false`.
- Orders result: `customer_references_checked: false`.

Once both tables exist, successful loads report `true` and have no orphan orders.
False does not mean that a missing counterpart was validated successfully.

This is a check enforced by the ingestion tools, not a persistent foreign key.
Manual SQL writes do not invoke it. A future coordinated replacement process is
needed to refresh both tables with a version whose identifiers change together;
these individual loaders deliberately reject an inconsistent intermediate state.

## Run the load

From the repository root:

```bash
./.tools/bin/uv run --locked python -m ai_business_analyst.data.load_customers \
  data/raw/olist_customers_dataset.csv \
  --database data/warehouse/ai_business_analyst.duckdb
```

With orders already present, the result is:

```json
{
  "source_file": "olist_customers_dataset.csv",
  "database_path": "data/warehouse/ai_business_analyst.duckdb",
  "table_name": "staging.customers",
  "row_count": 99441,
  "order_references_checked": true
}
```

Rerunning the existing orders command also checks the relationship before commit.
Both loaders reject duplicate record keys, missing required values, malformed
sources, and empty snapshots. Invalid postal prefixes fail the customer load;
invalid nonblank timestamps fail the orders load. Existing valid snapshots survive
these failures. As before, a first failed attempt can leave a database file without
a committed target table.

## First business join

```bash
./.tools/bin/uv run --locked python - <<'PY'
import duckdb

with duckdb.connect(
    "data/warehouse/ai_business_analyst.duckdb", read_only=True
) as connection:
    result = connection.execute("""
        SELECT customers.customer_state, COUNT(*) AS delivered_order_count
        FROM staging.orders AS orders
        JOIN staging.customers AS customers
            ON orders.customer_id = customers.customer_id
        WHERE orders.order_status = 'delivered'
        GROUP BY customers.customer_state
        ORDER BY delivered_order_count DESC
    """).df()
    print(result.to_string(index=False))
PY
```

The top three states have 40,501 (SP), 12,350 (RJ), and 11,354 (MG) delivered-status
orders. The groups sum to 96,478, matching the source status count. This example
uses the recorded status; it does not exclude delivered orders with missing
delivery timestamps or impose a delivery-duration eligibility rule.

## Validation and limitations

The full suite has 105 passing cases: the previous 68 plus 27 customer-load cases
and ten cross-table cases. Tests use synthetic fixtures and temporary databases.
They cover both bootstrap orders, rollback in both replacement paths, first-load
failure, idempotence, unused customers, many orders referencing one customer,
prefix formats, source text preservation, and unrelated database objects.

Real-data validation compared customers with the original CSV and compared every
row and value in both tables after reloading each source. Counts, primary keys,
nulls, postal formats, logical identities, geographic totals, and source digests
were reconciled. The SQL resource is included in package validation.

Next, profile and load order items, products, and sellers before defining monetary
metrics. No LLM-generated query executor is implemented by this increment.

## Extension: item and catalog references

The commerce increment extends the shared check to every available relationship:
orders/customers and items/orders/products/sellers. The checks run inside this
loader's transaction too, so a parent reload cannot orphan existing items. The
original orders/customer result field remains unchanged. See
[commerce ingestion](commerce-ingestion.md) and
[decision 0004](decisions/0004-commerce-snapshots-and-money.md) for the full policy.

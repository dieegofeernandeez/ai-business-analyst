# 0002: Atomic typed orders snapshot

- Status: Accepted for the orders ingestion increment
- Date: 2026-12-28

## Context

The original Olist orders file contains 99,441 records. Order identifiers are
nonblank and unique, timestamps have an observed source format, and optional
dates have missing values and chronology anomalies. A repeatable typed snapshot
is needed before analytical joins or model-generated queries.

## Decisions

1. Load only `staging.orders` into the ignored local DuckDB warehouse. Keep source
   CSVs immutable and separate from generated artifacts.
2. Share column names, header validation, and timestamp format between profiling
   and ingestion through a small orders-specific contract module.
3. Use DuckDB's bulk CSV reader with explicit string types and no inference.
   Normalize blank values to NULL, preserve nonblank strings, and parse timestamps
   explicitly before insertion into the constrained table.
4. Enforce an order primary key and required values. Keep optional dates nullable;
   do not enforce chronological checks or a closed status enum at this layer.
   Do not impose a customer uniqueness or foreign-key constraint yet.
5. Replace the orders table within one explicit transaction, using application-owned
   schema SQL stored as a package resource. Roll back on failure, preserve unrelated
   objects, and reject empty snapshots.
6. Define idempotence as equality of loaded rows and values after repeating the
   same input, rather than equality of database file bytes.
7. Test errors with actual temporary DuckDB databases and synthetic CSVs. Verify
   packaging of the SQL resource as well as a load against the real inspected source.

## Consequences

- Rebuilding a static snapshot is simple and deterministic at the data level.
- A changed valid source replaces previous orders; no ingestion history or
  incremental merge is implemented.
- Source anomalies remain available for explicit metric eligibility rules.
- Failed loads retain an existing valid snapshot, though a first failed attempt
  may leave a database file without a committed orders table.
- Full replacement will need reconsideration when dependent foreign keys,
  incremental sources, or concurrent ingestion are introduced.
- The loader is a trusted ingestion tool, not the future application query executor.
- SQL resources must remain in package build validation.

See [the ingestion walkthrough](../orders-ingestion.md) for commands and behavior.

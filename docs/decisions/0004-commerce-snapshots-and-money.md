# 0004: Commerce snapshots, reference graph, and exact money

- Status: Accepted for the current data-foundation increment
- Date: 2026-12-30

## Context

Orders and customers are loaded as atomic snapshots. Business value requires
items, which references orders, products, and sellers. Source profiling found
unique composite item keys, monetary text with at most two decimal places,
integral product metadata, and legitimate missing product attributes.

## Decisions

1. Use explicit packaged SQL schemas for the three new tables. Preserve source
   field names, nullable product metadata, zero values, postal leading zeroes,
   and source strings. Enforce the item composite key and catalog primary keys.
2. Reuse an allowlisted three-table contract and loader for the common format,
   conversion, and snapshot workflow. Do not introduce an arbitrary ETL framework
   or dynamically supplied SQL identifiers. Keep orders and customers APIs stable.
3. Store item price and freight as `DECIMAL(18,2)`. Validate textual numeric
   precision before casting, rejecting extra fractional digits rather than
   rounding. Integral decimal metadata is accepted; fractional metadata fails.
4. Require orders, products, and sellers before the first item load. Check every
   available reference edge inside every loader's transaction, including parent
   reloads. Preserve explicit bootstrap deferral for absent endpoints.
5. Continue ingestion-time checks rather than permanent foreign keys, consistent
   with transactional DROP/CREATE snapshots. Do not add a bypass flag. Coordinated
   multi-table version changes and concurrent ingestion remain separate work.
6. Define delivered merchandise value as item-price sum by purchase month,
   excluding freight. Keep its fixed SQL separate from ingestion and execute it
   read-only through a typed Python boundary. Do not label it profit or recognized
   revenue. Document coverage and missing-item behavior.
7. Keep exact `Decimal` values through validation and serialize monetary JSON as
   strings. Use synthetic hand-calculated fixtures and independent CSV/Decimal
   reconciliation for the real snapshot.

## Alternatives and consequences

Floating-point money is convenient for plotting but can introduce binary
representation differences. Exact cents are appropriate for the observed source;
a future currency or precision change needs an explicit contract revision.

Inferring product types would retain integral values as floats and leave schema
decisions to the reader. Explicit integers with NULLs make missingness and
fractional-value rejection predictable. Nonnegative checks preserve observed
zeroes without inventing a positive-only domain.

Checking only the child load would allow later parent replacements to orphan
existing items. The full available graph costs additional scans but protects the
small static warehouse through all supported loaders. It does not constrain
manual writes or make a sequence of separate loads a coordinated version upgrade.

The first metric needs only an orders-to-items join. Adding catalog joins or
payments prematurely could filter unknown categories or multiply monetary rows.
The chosen query exposes its grain and counts without unnecessary joins.

See [commerce ingestion](../commerce-ingestion.md), [metric definitions](../metrics.md),
and [real-load evidence](../data/commerce-load-validation.json).

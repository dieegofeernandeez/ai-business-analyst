# Project status

For the concise milestone map, current capabilities, and proposed next increments,
see the [project overview](project-overview.md). Keep both documents aligned when
the implementation checkpoint changes.

## Active milestone

Data Foundation is complete for the initial six-table Olist version-2 scope.
The user explicitly authorized all remaining foundation blocks: payment loading,
per-order monetary comparison, reference questions, and complete reconstruction.
LLM integration is next and has not been implemented. See the
[completion checkpoint](data-foundation.md) for scope, commands, and limits.

The authorized setup includes package scaffolding, project-local uv, an isolated
environment, a dependency lock, project instructions, Ruff/Pytest configuration,
documentation, and a CI workflow. Commits and pushes require separate explicit
authorization.

The original archive, nine CSVs, and generated warehouse are local and ignored by
Git. Orders and customers each contain 99,441 typed records. Products has 32,951,
sellers 3,095, items 112,650, and payments 103,886. All five reference edges
pass; per-order aggregation avoids item/payment join fan-out. Commits and pushes
still require separate explicit authorization.

## Data Foundation completion

- Added explicit payment SQL and load_payments.py: required fields, composite
  positive-sequence key, nonnegative installments, exact cents, preserved zeroes
  and source labels, strict CSV handling, transactional replacement and rollback.
- Extended all loader reference checks with payments/orders, including protection
  when an order with payments but no items is removed during parent reload.
- Added fixed per-order item/payment aggregation with nullable monetary results
  and exact comparison categories, plus a read-only grouped CLI.
- Added six reference questions: five trusted SQL answers and one authored
  insufficient-data example. Exact expected results can be verified without an
  API, and expected JSON is never treated as executable SQL.
- Added a complete new-file builder: private same-filesystem candidate, six loads
  in dependency order, full graph checks, atomic non-overwriting publication,
  cleanup on failure, and protection against a competing output file.
- Added 31 integration cases. Full suite: 247 passing offline tests; Ruff passes.
- Loaded actual payments and compared every typed value with CSV conversion.
  Preserved the five earlier snapshots, reloaded all six sources, and compared
  every row after complete fresh reconstruction. All nine raw digests match.
- Independently reconciled all 99,441 per-order outputs and all five SQL reference
  answers using CSV and Decimal. Earlier monthly metric output is unchanged.
- Observed 98,089 exact matches, 576 differences, 775 missing-item orders, and one
  missing-payment order. Differences are diagnostic, not inferred business causes.
- Added foundation evidence, reconciliation summary, and reference answers under
  docs/data/. Updated dictionary, overview, architecture, commands, and decision 0005.
- No new dependencies, global configuration, paid services, commits, or pushes.

## Payment source profiling (previous checkpoint)

- Added payments_schema.py for the five-field source structure and
  profile_payments.py for aggregate-only source inspection and CLI output.
- Added a four-record synthetic fixture and 49 cases covering payment grain,
  installments, blanks, exact numeric formats/ranges, typed-key duplicates,
  preserved labels, malformed sources, and CLI use outside the repository.
- Extracted existing numeric constants to numeric_contracts.py and NumericProfile
  to profile_types.py for reuse. All five previous saved profile outputs are
  identical when regenerated; commerce behavior and JSON reports are unchanged.
- Observed 103,886 records for 99,440 orders, unique valid candidate keys,
  no blank cells, and no invalid nonblank numeric values. There are 2,961 orders
  with multiple payment records, a maximum of 29 records per order, nine zero
  amounts, and two zero-installment records. Values and labels remain preserved.
- Reconciled counts, keys, numeric summaries, methods, and distributions with
  independent in-memory DuckDB queries. Total across all payment records and
  statuses is exact 16,008,872.12 in source monetary units.
- Compared source coverage: zero unmatched payment order IDs, and one delivered
  order without payment records. This is an observed gap, not an imputed zero or
  a permanent reference constraint.
- Saved payments-profile.json and payments-profile-validation.json, added
  payments-profiling.md, and updated the overview and data dictionary.
- Verified all nine source digests and warehouse bytes are unchanged. No payment
  table, loader, reconciliation metric, LLM workflow, or new dependency was added.
- Full offline suite: 216 passing tests. Ruff and locked synchronization pass;
  source/wheel contents and installed-wheel payment profiling pass. The isolated
  wheel check also loads/profiles the five earlier synthetic tables and returns
  the exact 0.30 metric using the extracted shared numeric rules.

## Commerce snapshots and first monetary metric

- Added fixed source contracts, a shared three-table profiler and loader, and
  explicit packaged SQL schemas for products, sellers, and order items.
- Profiled composite keys, blanks, exact numeric summaries, date formats, and
  seller postal formats. Profile digests match the acquisition manifest.
- Loaded products and sellers before items. Enforced the item composite key,
  nullable integral product metadata, five-digit seller prefixes, and exact
  nonnegative DECIMAL(18,2) price and freight without rounding extra digits.
- Extended relationship checks to every available edge in every loader, protecting
  item references on child and parent reloads. Items requires its three parent
  tables. Absent endpoints remain explicitly deferred during other bootstrap loads.
- Moved TimestampProfile to the shared profile-types module. Both previously saved
  orders and customers reports remain identical when regenerated.
- Added a fixed read-only monthly delivered-item-value query and typed analysis
  function/CLI. It uses purchase month and excludes freight; monetary JSON uses
  strings. It is not a general query endpoint or accounting revenue calculation.
- Compared every newly loaded value with standard-library CSV parsing and explicit
  conversions. Reloaded each new source and compared all five snapshots exactly.
  Existing orders/customers and all nine raw CSV digests remain unchanged.
- Verified zero orphans, 112,650 rows after the full item/catalog join, 775 orders
  without items, and zero delivered orders without items.
- Reconciled all 23 monthly results independently using CSV and Decimal: 96,478
  delivered orders, 110,197 items, and 13,221,498.11 in source monetary units.
- Saved three aggregate profiles, commerce-load-validation.json, and the monthly
  result under docs/data/. Added commerce-ingestion.md, metrics.md, and decision 0004.
- No new dependencies, global configuration, commits, or pushes were introduced.

## Customer ingestion and references

- Added explicit customer schema SQL and a transactional loader preserving text,
  leading zeroes, and repeated logical identities. Required values, duplicate
  record IDs, malformed sources, empty snapshots, and invalid postal formats fail.
- Shared CSV preparation and path protection with orders via csv_ingestion.py.
- Added reference validation before commit in both loaders. Missing counterpart
  tables defer the check explicitly; successful two-table loads check zero orphans.
- Added 27 customer-load integration cases and ten cross-table cases covering
  rollback in either direction, bootstrap, repeated loads, and valid unused parents.
- Loaded the actual customer CSV and reloaded both sources. Every row and value
  was retained, customer rows match the original CSV, and source bytes are unchanged.
- Verified 99,441 customers, 99,441 orders, zero orphans, and 99,441 joined rows.
  Delivered-status geographic groups reconcile to 96,478 orders.
- Saved docs/data/customers-load-validation.json and documented the workflow in
  docs/customers-ingestion.md and decision 0003.
- These are ingestion-time checks, not permanent foreign keys. Manual SQL writes
  and coordinated multi-table version changes require separate handling.
- No dependency or global configuration was added; no commits or pushes were
  performed by the assistant.

## Customer contract and profiling

- Added customers_schema.py with the five expected source columns and header
  validation shared with subsequent customer ingestion.
- Added a read-only customer profiler and CLI. It reports nulls, identifier
  cardinalities, logical-identifier repetition, postal formats, leading zeroes,
  city-name counts, and state counts without exposing source rows or identifiers.
- Moved the existing IdentifierProfile model into profile_types.py for reuse by
  both profilers. The real orders profile remains identical after this refactor.
- Added a three-record synthetic customer fixture and 29 profiling test cases.
- Profiled the original customer file and independently reconciled the aggregate
  results with in-memory DuckDB queries, without changing the existing warehouse.
- Saved docs/data/customers-profile.json and documented its meaning in
  docs/customers-profiling.md and the data dictionary.
- Observed 99,441 records, unique nonblank customer_id values, 96,096 distinct
  customer_unique_id values, 2,997 logical identifiers with multiple records,
  zero blank cells, and zero invalid nonblank postal-prefix formats.
- There are 23,995 records with a format-valid prefix starting with zero,
  supporting the proposed VARCHAR storage policy. Prefix validity means five
  ASCII digits, not a verified postal registry or geolocation match.
- That profiling increment was read-only. The subsequent loader and reference
  checks are described above.

## Typed orders ingestion

- Added a shared orders CSV contract and header validator; the profiler reuses it.
- Added explicit schema SQL as a package resource and a bulk DuckDB loader with a
  command-line entry point. The loader replaces only staging.orders.
- The loader normalizes blanks to NULL, retains nonblank text, parses timestamps
  explicitly, enforces an order primary key and required fields, and retains
  optional null dates and chronology anomalies.
- Replacement uses one transaction with rollback on failure. Empty snapshots are
  rejected. Other database tables are retained.
- Added 27 synthetic integration cases for types, constraints, repeatability,
  rollback, unrelated objects, malformed sources, source path handling, and CLI use.
- Loaded the actual inspected CSV into data/warehouse/ai_business_analyst.duckdb,
  then repeated the load and compared every row and value.
- Reconciled nulls, statuses, timestamp ranges, and anomaly counts with the source
  profile. Original source bytes remain unchanged; no persistent CSV view is kept.
- Saved docs/data/orders-load-validation.json and docs/orders-ingestion.md, and
  recorded the design in decision 0002.
- No dependencies, global configuration, commits, or pushes were added by the
  assistant during this increment.

## Acquisition and orders profiling

- Rechecked public source metadata against the recorded reference, version 2,
  license, and total bytes before downloading.
- Downloaded an explicit version-2 archive: 44,717,580 bytes.
- Validated its nine file names and uncompressed sizes before extraction, and
  refused to overwrite originals. The original archive and CSVs are preserved.
- Counted logical records, checked UTF-8 decoding and consistent CSV field widths,
  and recorded headers, local sizes, and SHA-256 digests for every file in
  docs/data/olist-acquisition.json.
- Added a reusable read-only orders profiler and synthetic tests. Its JSON output
  contains aggregates without individual source records or identifiers.
- Recorded the observed orders profile in docs/data/orders-profile.json and
  explained findings and proposed types in docs/data-dictionary.md.
- Orders: 99,441 rows, with nonblank and unique order_id and customer_id values.
  Later read-only exploration for the dataset walkthrough found 96,096 distinct
  customer_unique_id values in customers and complete orders-to-customer coverage.
  Customer ingestion and repeatable relationship tests are now implemented.
- Flagged 166 carrier handoffs before purchase, 23 customer deliveries before
  carrier handoff, and 8 delivered orders without a valid customer delivery date.
  Nonblank timestamp parsing failures: zero. Originals were not cleaned or edited.
- No dependencies, global configuration, commits, or pushes were added by the
  assistant during this increment.

## Source discovery

- Queried Kaggle's public dataset metadata and file-inventory endpoints without
  credentials, extra dependencies, or a dataset download.
- Recorded publisher-reported version 2, license CC BY-NC-SA 4.0, and nine CSVs.
- Confirmed that the listed file sizes sum to 126,186,995 bytes and that the
  inventory response has no additional page.
- Added docs/data-source.md and a reduced public metadata snapshot under docs/data/.
- Read the Creative Commons license deed and documented source attribution and
  the separation between metadata evidence and future CSV profiling.
- CSV column metadata was absent during discovery. Acquisition and orders profiling
  have now supplied the local observations described above.

## Implementation

- Added the initial package and Python 3.14.4 pin.
- Installed uv 0.14.0 in `.tools/bin/` and dependencies in `.venv/`, with
  `.cache/uv/` as the repository-local cache. No global configuration was changed.
- Declared DuckDB, Pandas, and Pydantic as runtime dependencies.
- Declared Pytest and Ruff as development dependencies.
- Added an offline data-stack integration smoke test.
- Added architecture documentation and a foundation decision record.
- Added GitHub Actions quality, test, and package build checks.
- Added ignore rules for local tooling, credentials, data, and database artifacts.
- Generated `uv.lock` from PyPI, including exact transitive dependency versions.

## Verified environment

| Component | Installed version |
| --- | --- |
| Python | 3.14.4 |
| uv | 0.14.0 |
| DuckDB | 2.0.1 |
| Pandas | 3.1.2 |
| Pydantic | 2.14.4 |
| Pytest | 9.2.0 |
| Ruff | 0.17.8 |

## Validation

- Locked dependency synchronization succeeds offline after the initial download.
- Ruff lint and formatting checks pass.
- Pytest: 247 offline tests pass on CPython 3.14.4: 216 existing plus 31
  foundation completion integration cases. Coverage includes exact money, typed-key behavior,
  relationship protection, rollback, and missing-observation behavior.
- Source distribution and wheel builds pass using uv's bundled build backend.
- Archive inspection confirms that the package is present, tests are included in
  the source distribution, and local tooling, caches, and the environment are
  excluded.
- The wheel installs without dependencies into a temporary environment and its
  application package imports from outside the repository in isolated mode.
- Git ignore checks confirm that local tooling, credentials, data, and generated
  databases are ignored while future synthetic fixture paths remain trackable.
- GitHub Actions has been configured. Hosted run status has not been queried.

The integration test also confirms that DuckDB's Pandas conversion turns decimal
values into floating-point values. Exact monetary assertions use Python `Decimal`
values obtained before DataFrame conversion.

Completion passed lint and all 247 tests. Every typed payment value matches its
source, the five earlier snapshots were preserved, all six reload paths are
repeatable, and a fresh rebuild matches every typed value. All nine raw digests
remain unchanged. CSV/Decimal calculations independently reconcile every order
and all five SQL reference answers.

The installed wheel reconstructed all six real snapshots outside the repository
in isolated mode and reproduced the reference answers, reconciliation summary,
and earlier monthly metric. Altering an expected answer correctly failed with
exit code 2. Package resources, ignore rules, JSON artifacts, and local document
links were checked. The wheel check reused locked third-party dependencies;
it was not a fresh download or clean dependency resolution. The earlier profiling
checkpoint's unchanged warehouse-byte claim applies only to that read-only step.

No commits or pushes have been performed by the assistant. At the start of source
discovery the working tree was clean, the branch tracked origin/chore/project-setup,
and the setup files were already committed in 07bd80c.

## Outstanding questions

- Docker and VS Code WSL interoperability could not be verified during inspection.
- The publisher's license label is confirmed. Applicable terms for any future
  publication of data or derived artifacts must be considered for that use.
- Six tables, five reference edges, per-order reconciliation, and six reference
  examples are implemented and checked. Reviews, geolocation, and category
  translations remain unimplemented beyond acquisition inspection; add them when
  a scoped business question needs them.
- The typed orders load preserves nullable dates and chronology anomalies.
  Future metric eligibility rules must be explicit.
- Full replacement is designed for the current static snapshot and ingestion
  process. Dependent foreign keys or incremental sources require revisiting it.
- Future LLM and interface dependency compatibility is not verified by this setup.

## Next milestone

The user asked how logical components relate to repositories and production
deployments. Added components.md and linked it from architecture, README, and
overview. The proposal keeps one repository/package, three initial operational
units (data job, backend, web), and internal module boundaries introduced when
needed. Current source paths and CLIs are preserved; no service or container is
implemented by this documentation change. The full suite was not rerun; the
latest implementation result remains 247 passing tests.

Begin a separately scoped LLM integration increment: expose the documented
schema/metric context and obtain a structured SQL proposal for a bounded question.
Check model/SDK availability and cost at that point. Generated SQL must not execute
until query policy is implemented; the current fixed SQL is application-owned.
The current request authorized completion of Data Foundation, not later phases.

Continue identifying component, learning objective, connection to the future
assistant, and validation evidence before each block. No commits or pushes have
been performed by the assistant. Hosted CI run status remains unqueried.

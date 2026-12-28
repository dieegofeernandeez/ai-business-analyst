# Project status

## Active milestone

Week 1: typed orders ingestion, explicitly requested by the user on 2026-12-28.
Initial setup, source acquisition, profiling, and the dataset walkthrough are
complete. The first typed snapshot and its validation are now complete.

The authorized setup includes package scaffolding, project-local uv, an isolated
environment, a dependency lock, project instructions, Ruff/Pytest configuration,
documentation, and a CI workflow. Commits and pushes require separate explicit
authorization.

The original archive, nine CSVs, and generated warehouse are local and ignored by
Git. `staging.orders` contains 99,441 typed records. Customer and item ingestion
are next; commits and pushes still require separate explicit authorization.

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
  Customer ingestion and repeatable relationship tests are not implemented yet.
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
- Pytest: 39 offline tests pass on CPython 3.14.4: one data-stack integration test,
  eleven profiling cases, and 27 transactional loading cases.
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

The current increment reran lint and all 39 tests. The real warehouse matches its
source profile and the repeated load reproduced all values. Build contents and SQL
resource use were checked with an installed wheel outside the repo, sharing the
existing locked runtime dependencies without editable-source imports. Warehouse
ignore rules and documentation links are checked as part of completion. No API
credentials are required by the loader.

No commits or pushes have been performed by the assistant. At the start of source
discovery the working tree was clean, the branch tracked origin/chore/project-setup,
and the setup files were already committed in 07bd80c.

## Outstanding questions

- Docker and VS Code WSL interoperability could not be verified during inspection.
- The publisher's license label is confirmed. Applicable terms for any future
  publication of data or derived artifacts must be considered for that use.
- File headers and row counts are observed for all files. Orders has a reusable
  profiler and typed loader. Selected cross-file keys and cardinalities were
  explored read-only; dedicated validators, loaders, and business metrics for
  those tables are still pending.
- The typed orders load preserves nullable dates and chronology anomalies.
  Future metric eligibility rules must be explicit.
- Full replacement is designed for the current static snapshot and ingestion
  process. Dependent foreign keys or incremental sources require revisiting it.
- Future LLM and interface dependency compatibility is not verified by this setup.

## Next milestone

Review the typed load walkthrough, then implement repeatable customer and item
validation and ingestion. Reconcile relationships and define initial metrics
before analytical joins. No LLM, backend, or UI work is part of this increment.

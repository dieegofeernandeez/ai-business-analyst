# Data Foundation checkpoint

## Scope and completion

Data Foundation is complete for the initial six-table analytical scope: customers,
orders, products, sellers, items, and payments from the acquired Olist version-2
snapshot. The user authorized completing the remaining data-foundation blocks.
The next phase is bounded LLM integration, with its own implementation scope.

Completion evidence:

- Reusable source profiles and explicit typed schemas for the six loaded tables.
- Transactional per-table replacement and five checked reference edges.
- Exact monetary types, explicit grains, status/date eligibility, and NULL policy.
- A delivered monthly merchandise metric and per-order payment/item comparison.
- Five trusted SQL reference answers and one authored insufficient-data example.
- A complete new-file rebuild matching all six existing snapshots value for value.
- Independent CSV/Decimal verification of every reconciliation row and SQL answer.
- 247 offline tests and passing Ruff checks; build and installed-wheel checks.

See [validation evidence](data/data-foundation-validation.json),
[payment ingestion](payments-ingestion.md), [reconciliation](order-reconciliation.md),
and [decision 0005](decisions/0005-foundation-completion.md).

## Reconstruct all six tables

With the original six required CSVs under `data/raw/`, run:

```bash
./.tools/bin/uv run --locked python -m ai_business_analyst.data.build_warehouse \
  --raw-directory data/raw \
  --database data/warehouse/rebuilt.duckdb
```

Choose a new target path for each reconstruction. Existing paths are refused,
including a file created by another writer during the build. The source directory
cannot contain the output target. The command creates a private candidate on the
same filesystem, loads in dependency order, validates the graph, closes the
connections, and publishes with an atomic hard link. Failure cleans up the
candidate and does not publish an incomplete warehouse.

This publication method targets the local WSL/Linux filesystem with hard-link
support. It is not a distributed deployment or cross-version migration strategy.
Individual loader commands remain available for replacing one static snapshot;
the builder deliberately does not overwrite existing databases.

Downloaded source files and rebuilt warehouses remain ignored by Git. Builds need
no API credentials or new dependencies. Other checkouts acquire the dataset
separately according to [source provenance and attribution](data-source.md).

## Reference questions and expected answers

| ID | Business question | Grain and definition |
| --- | --- | --- |
| `orders_by_status` | How many orders have each recorded status? | One row per status, all orders |
| `monthly_delivered_item_value` | What is delivered merchandise value by purchase month? | Delivered status, purchase month, item price only |
| `payments_by_type` | What amounts are recorded for each payment method? | All statuses, one amount per payment row; order counts can overlap across methods |
| `orders_without_payments` | Which statuses have orders without payment records? | Count absent records, preserving the distinction from zero amounts |
| `payment_reconciliation` | How do payments compare with items plus freight per order? | Aggregate each child first, then summarize exact differences and missingness |
| `net_profit` | What was net profit? | Authored insufficient-data outcome: costs and a complete fee/refund ledger are absent |

Definitions and fixed SQL resource names live in
[reference_questions.py](../src/ai_business_analyst/analysis/reference_questions.py).
The [expected answers](data/reference-answers.json) include definitions, assumptions,
and aggregate rows without individual order IDs. Decimal amounts are JSON strings.
Results are ordered deterministically and tied to the acquisition manifest's
source digests and the metric definitions. Empty groups are omitted.

Print all reference answers:

```bash
./.tools/bin/uv run --locked python -m ai_business_analyst.analysis.reference_questions
```

Verify a rebuilt warehouse against the saved expected answers:

```bash
./.tools/bin/uv run --locked python -m ai_business_analyst.analysis.reference_questions \
  --database data/warehouse/rebuilt.duckdb \
  --expected docs/data/reference-answers.json
```

A match reports six checked questions. A mismatch fails with exit code 2.
The verifier compares definitions and results; it never executes SQL from the
expected JSON. Do not regenerate the baseline automatically to accept a failure:
review source version, schema, and business-definition changes first.

This is a deterministic data/query baseline for future text-to-SQL evaluation.
It does not evaluate an LLM, route arbitrary questions, or automatically detect
every insufficient-data situation. The profit example is explicitly authored.

## Validation and practical limits

Run the normal locked synchronization, Ruff, Pytest, and build commands from the
[README](../README.md). Default tests use synthetic sources with hand-calculated
totals. Original data is unnecessary for that suite. Real-source reconciliation
was a separate verification, recorded under `docs/data/`.

The current scope supports sequential static-snapshot ingestion, fixed trusted
SQL, and a small set of explicit metric definitions. Reviews, geolocation, and
category translations can be added when a business question needs them.
Production concurrency, incremental feeds, arbitrary generated SQL, external
function restrictions, time/resource limits, Gemini integration, agent decisions,
API/UI, live-model evaluation, and deployment remain future work.

Read-only access alone is not a complete policy for generated DuckDB SQL. The next
phase must keep model proposals separate from execution until the query policy
exists. Existing tests and documentation support engineering quality but are not
evidence of a deployed or fully evaluated AI application.

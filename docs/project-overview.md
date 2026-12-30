# AI Business Analyst: progress map

**Current position: Data Foundation complete for the initial six-table scope.
Next phase: LLM integration and structured text-to-SQL proposals.**

The application goal is business questions answered with checked SQL, computed
numbers, explanations, and charts. The executable deliverable today is a
reproducible local data foundation with fixed trusted analytical queries. The user
explicitly authorized completing the remaining foundation blocks.

This is a manually maintained overview. Use [project status](project-status.md)
for history, [architecture](architecture.md) for boundaries, and the
[completion checkpoint](data-foundation.md) for commands and detailed evidence.
The original six-week labels are a sequence of phases, not calendar deadlines
or a percentage estimate.

For the distinction between repositories, modules, and runtime deployment units,
see the [component map](components.md). It proposes a data preparation job,
an analyst backend, and a web interface, sharing one repository and Python package.

## Project route

```mermaid
flowchart TD
    F["1. Data Foundation — COMPLETE: initial scope"]
    L["2. LLM integration — NEXT, not started"]
    Q["3. SQL policy and orchestration — PENDING"]
    U["4. API and interface — PENDING"]
    E["5. AI evaluation and observability — PENDING"]
    D["6. Deployment — PENDING"]
    F --> L --> Q --> U --> E --> D
    style F fill:#dcfce7,stroke:#15803d,color:#111827
    style L fill:#dbeafe,stroke:#1d4ed8,color:#111827
```

| Phase | State | Intended outcome |
| --- | --- | --- |
| 1. Data Foundation | Complete for initial scope | Six typed snapshots, checked relationships, exact metrics, reference answers, repeatable reconstruction |
| 2. LLM integration | Next, not started | Gemini proposes structured SQL from documented schema and metric context |
| 3. SQL policy and orchestration | Pending | Validate and bound execution, coordinate tools and clarification with LangGraph |
| 4. Backend and frontend | Pending | FastAPI, Streamlit, and Plotly |
| 5. AI evaluation and observability | Pending | Evaluate generated answers, grounding, latency, and model usage |
| 6. Deployment and portfolio documentation | Pending for complete application | Reproducible deployment and demonstration |

Tests, CI configuration, and documentation already support development. The six
reference examples are a data/query baseline, not evidence that an LLM or agent
has been evaluated. Generated SQL must not execute until query policy exists;
read-only DuckDB access alone is insufficient. Later-phase dependencies and paid
services have not been added.

## What works today?

| Deliverable | Evidence or entry point |
| --- | --- |
| Locked Python environment, uv, Ruff, Pytest, and package builds | [README](../README.md), [foundation decision](decisions/0001-project-foundation.md) |
| Preserved original archive and nine CSVs, source inventory and digests | [Source provenance](data-source.md), [manifest](data/olist-acquisition.json) |
| Six reusable source profiles and typed transactional loaders | [Dictionary](data-dictionary.md), [orders](orders-ingestion.md), [customers](customers-ingestion.md), [commerce](commerce-ingestion.md), [payments](payments-ingestion.md) |
| Five reference checks, including on parent reload | [Payment ingestion policy](payments-ingestion.md) |
| Exact monthly delivered merchandise value | [Metric definition](metrics.md) |
| Per-order item/payment comparison without join multiplication | [Reconciliation](order-reconciliation.md) |
| Five trusted SQL answers and one authored insufficient-data example | [Reference questions](data-foundation.md), [expected answers](data/reference-answers.json) |
| Atomic complete reconstruction to a new file | [Build walkthrough](data-foundation.md) |
| 247 passing offline synthetic tests | [Tests](../tests/), [CI configuration](../.github/workflows/ci.yml) |

The warehouse is `data/warehouse/ai_business_analyst.duckdb`. Downloaded data and
warehouses are ignored by Git. Synthetic fixtures remain trackable. Original
source files and API credentials are unnecessary for default tests.

## Available data and observations

| Table | Grain | Records |
| --- | --- | ---: |
| `staging.customers` | Customer record; logical identities may repeat | 99,441 |
| `staging.orders` | Order | 99,441 |
| `staging.products` | Product | 32,951 |
| `staging.sellers` | Seller | 3,095 |
| `staging.order_items` | Item position within an order | 112,650 |
| `staging.order_payments` | Payment record within an order, distinct from installments | 103,886 |

The reference graph covers orders/customers, items/orders/products/sellers,
and payments/orders. All five checks pass. These are ingestion-time checks;
manual SQL writes and coordinated version changes require separate handling.

The first monthly metric covers 96,478 delivered orders, 110,197 items, and exact
merchandise value 13,221,498.11 in source monetary units, excluding freight.
It is not profit or recognized accounting revenue.

The all-status per-order comparison finds 98,089 exact matches, 576 differences,
775 orders missing items, and one missing payments. Missing monetary values remain
NULL. Recorded zeroes stay zero. Differences do not establish business causes.

## How was completion checked?

The latest full offline suite passes 247 tests, including 31 completion cases
with hand-calculated totals, one-cent differences, every missing-data category,
rollback, parent reload protection, complete builds, and publication conflicts.
Ruff, source/wheel builds, and installed-wheel use outside the repository are
checked. Installed-wheel checks reuse existing locked third-party dependencies;
they are not fresh dependency downloads. Hosted CI run status remains unqueried.

Real-source validation independently parsed CSVs and reconciled all 99,441
per-order outputs and all five SQL reference answers using Decimal. Each typed
payment value matches its source. Reloading all six snapshots and reconstructing
a fresh warehouse preserves every typed value. Original CSV digests still match.
See [validation evidence](data/data-foundation-validation.json) and
[comparison totals](data/order-reconciliation-summary.json).

## What have you learned, and what comes next?

This milestone develops Data Engineering and Analytics Engineering experience:
source contracts, grain, exact types, transactional loads, reference coverage,
NULL versus zero, aggregation correctness, reproducibility, and tests.
These definitions and examples will support the future assistant's context and
correctness checks.

The next proposed increment is a bounded LLM adapter: inspect current Gemini
availability and cost, expose schema/metric context, and obtain a structured SQL
proposal for a supported question. Model proposals, query validation, controlled
execution, and agent decisions are separate responsibilities. This roadmap is
not authorization to implement later phases.

Reviews, geolocation, and category translations can be added when a chosen
question needs them. Production concurrency, incremental feeds, arbitrary SQL,
API/UI, live-model evaluation, and deployment remain future work.

## Reproduce the checkpoint

Print the existing comparison:

```bash
./.tools/bin/uv run --locked python -m ai_business_analyst.analysis.reconciliation
```

Check the saved reference answers against the current warehouse:

```bash
./.tools/bin/uv run --locked python -m ai_business_analyst.analysis.reference_questions \
  --expected docs/data/reference-answers.json
```

For complete reconstruction to a new file, use the
[completion guide](data-foundation.md). For setup and checks use the
[README](../README.md). Update this overview and project status after each agreed
increment. Commits and pushes still require explicit user authorization.

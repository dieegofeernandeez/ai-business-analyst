# AI Business Analyst

A professional AI Engineering portfolio project for answering business questions
about public e-commerce data using natural language, SQL, and grounded analysis.

The planned application will generate and validate SQL, execute controlled queries
against DuckDB, analyze results with Python, and present interactive charts and
business conclusions. It will also recognize ambiguous questions and unavailable
information.

**Current stage:** Week 1, data foundation. Development tooling and an offline
integration checks are ready. Olist's original CSVs are acquired locally, and
99,441 typed orders are loaded into DuckDB with atomic snapshot replacement.
Customer and item ingestion follow; natural-language query features are planned.

## Requirements

- Ubuntu under WSL2, or a compatible Linux development environment.
- Standard CPython 3.14.4, recorded in `.python-version`.
- uv 0.14.0.

The setup uses a project-local uv installation and cache. It does not require
global Python packages, shell profile changes, Docker, or API credentials.

## Local setup

Run commands from the repository root. To install uv only for this repository,
download the official installer and run it in unmanaged mode:

```bash
curl --fail --location --silent --show-error \
  https://astral.sh/uv/0.14.0/install.sh \
  --output /tmp/ai-business-analyst-uv-install.sh

env UV_UNMANAGED_INSTALL="$PWD/.tools/bin" \
  sh /tmp/ai-business-analyst-uv-install.sh

./.tools/bin/uv --version
./.tools/bin/uv sync --locked
```

The first synchronization downloads dependencies and creates `.venv/`. If the
pinned interpreter is absent, uv may download it; to keep that download local too,
set `UV_PYTHON_INSTALL_DIR="$PWD/.tools/python"` for the synchronization command.
The initial WSL environment already has the pinned interpreter installed.

In VS Code connected to WSL, select `.venv/bin/python` as the Python interpreter.
Environment activation is optional because `uv run` selects the project environment.

## Development checks

```bash
./.tools/bin/uv run --locked ruff check .
./.tools/bin/uv run --locked ruff format --check .
./.tools/bin/uv run --locked pytest
./.tools/bin/uv build --no-cache
```

To apply formatting while developing:

```bash
./.tools/bin/uv run --locked ruff format .
```

The initial test exercises DuckDB persistence, read-only access, exact decimal and
date values, Pydantic validation, and Pandas conversion using synthetic data. It
does not download the Olist dataset or call external APIs. DuckDB's DataFrame
conversion represents the test's decimal aggregate as a floating-point value;
the exact monetary assertion uses DuckDB's Python `Decimal` result.

Package builds use a temporary cache so the repository-local dependency cache
stays outside the build inputs. Source distributions include the tests; local
tooling, caches, and the virtual environment are explicitly excluded.

GitHub Actions runs lint, formatting, tests, and a package build using the same
Python pin and dependency lock. Its hosted run status has not been checked by the
assistant.

## Repository structure

```text
.github/workflows/ci.yml       Continuous integration
src/ai_business_analyst/       Installable application package
src/ai_business_analyst/data/  Source profiling, shared contract, and orders loader
src/ai_business_analyst/data/sql/  Packaged staging schema SQL
tests/integration/            Offline data-stack and transactional loading tests
tests/unit/                   Profiling behavior and malformed-input tests
tests/fixtures/               Independently created synthetic CSVs
docs/architecture.md          Application boundaries and planned workflow
docs/data-source.md           Olist provenance, inventory, and inspection plan
docs/data-dictionary.md       Observed file structure and orders findings
docs/orders-ingestion.md      Typed loading walkthrough and inspection commands
docs/data/                    Metadata, source profiles, and load validation
docs/decisions/               Architecture decision records
docs/project-status.md        Current milestone and next step
AGENTS.md                     Instructions for future coding sessions
pyproject.toml                Package, dependencies, and tool configuration
uv.lock                       Resolved dependency versions
.python-version               Development and CI interpreter pin
```

Ignored local artifacts include `.tools/`, `.cache/`, `.venv/`, downloaded data,
generated DuckDB databases, and secrets. Synthetic test fixtures belong in
version control.

## Inspect the local orders CSV

The original files are stored in ignored `data/raw/` in this checkout. Other
checkouts must acquire them separately; see [source discovery](docs/data-source.md).

```bash
./.tools/bin/uv run --locked python -m ai_business_analyst.data.profile_orders \
  data/raw/olist_orders_dataset.csv
```

This command reads the source and prints aggregate JSON: row counts, identifier
uniqueness, blank cells, statuses, timestamp ranges, and chronology flags. It does
not create a database or print individual source rows. See the
[data dictionary](docs/data-dictionary.md) for definitions, findings, and proposed
database types. The CSVs stay unchanged, and profiling tests use synthetic files.

## Load orders into DuckDB

```bash
./.tools/bin/uv run --locked python -m ai_business_analyst.data.load_orders \
  data/raw/olist_orders_dataset.csv \
  --database data/warehouse/ai_business_analyst.duckdb
```

This command replaces only `staging.orders` within one transaction. Repeating the
same source produces the same rows. Duplicate keys, malformed input, invalid
dates, missing required values, and empty snapshots fail without replacing an
existing valid orders table. Optional dates and source chronology anomalies are
preserved. The generated database is ignored by Git.

The real snapshot has 99,441 orders. See the
[ingestion walkthrough](docs/orders-ingestion.md) for the schema, transaction
explanation, read-only inspection commands, and synthetic test cases. The
[validation record](docs/data/orders-load-validation.json) reconciles the loaded
table with the inspected source profile.

## Development roadmap

1. **Data foundation:** inspect Olist, define analytical grains and metrics, and
   implement reproducible ingestion and validation.
2. **LLM integration:** integrate Gemini and generate structured SQL proposals.
3. **Orchestration and query policy:** validate and execute SQL through a bounded
   workflow that can request clarification.
4. **Backend and frontend:** expose the application through FastAPI and Streamlit,
   with Plotly visualizations.
5. **Evaluation and observability:** measure answer correctness, grounding,
   execution behavior, latency, and model usage.
6. **Deployment and documentation:** package the application and document a
   reproducible demonstration within the available budget.

Dependencies for later phases will be introduced when needed. See
[architecture](docs/architecture.md), the
[foundation decision](docs/decisions/0001-project-foundation.md), and
[project status](docs/project-status.md) for scope and rationale.

## Data and contribution policy

The selected source is the
[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce).
Kaggle's public metadata identifies its license as
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
No dataset is bundled. See [source discovery](docs/data-source.md) for attribution,
the verified file inventory, and outstanding schema checks. Applicable terms must
be considered before publishing data or derived artifacts. Only public or
synthetic data is permitted.

Code, comments, and documentation use English. Changes are incremental and commits
use Conventional Commits. Commits, pushes, and paid services require explicit
user authorization.

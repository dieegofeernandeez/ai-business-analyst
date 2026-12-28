# Architecture

## Current milestone

Initial setup established an installable Python package, a locked development
environment, an offline integration check, and continuous integration. The current
data-foundation increment has acquired the original CSVs, checked file structure,
and profiled orders. A typed orders snapshot is now loaded atomically into
`staging.orders`. See [source discovery](data-source.md), the
[data dictionary](data-dictionary.md), and [orders ingestion](orders-ingestion.md).
Product features will be implemented incrementally after this foundation.

## Application boundaries

Use a modular monolith: one repository and one Python package, with modules added
as their responsibilities are implemented.

| Boundary | Responsibility | Planned phase |
| --- | --- | --- |
| Data foundation | Ingest public source data, validate it, and build analytical tables | Week 1 |
| LLM integration | Adapt the Gemini SDK and generate structured SQL proposals | Week 2 |
| Query policy and execution | Validate queries and execute them with bounded resources | Weeks 2–3 |
| Orchestration | Coordinate explicit steps, clarification, and bounded correction | Week 3 |
| Analysis | Compute results with trusted Python functions and build chart specifications | Incrementally, before UI integration |
| API and UI | Expose application services through FastAPI and Streamlit | Week 4 |
| Evaluation | Measure result correctness, grounded conclusions, latency, and usage | Week 5 |

The application service should be independent of FastAPI and Streamlit. The future
UI calls the API; business logic belongs in reusable application modules.

## Data foundation

- Preserve original downloaded files in ignored `data/raw/`.
- Build the DuckDB warehouse in ignored `data/warehouse/`.
- Keep source loading and database writes separate from analytical execution.
- Establish explicit types and table grain before designing joins or metrics.
- Document keys, relationships, missing values, and observed data limitations.
- Define metrics with a formula, units, filters, and date basis.
- Use SQL for joins and aggregation; use Pandas for bounded result analysis.
- Verify dataset licensing and attribution before redistribution.

Original CSVs are now stored locally in ignored `data/raw/`, with aggregate
inspection artifacts tracked under `docs/data/`. The ignored warehouse at
`data/warehouse/ai_business_analyst.duckdb` contains the typed orders snapshot.
Its types and constraints come from packaged SQL; the source contract is shared
between profiling and ingestion. Full snapshot replacement runs inside one
transaction, retaining an existing valid snapshot on failure and preserving
source anomalies. See [decision 0002](decisions/0002-orders-snapshot-ingestion.md).
Cross-table ingestion and business metric definitions are subsequent increments.

## Future question workflow

1. Interpret the question using the exposed schema and metric definitions.
2. Request clarification or report missing information when necessary.
3. Generate a structured SQL proposal in the DuckDB dialect.
4. Validate syntax, tables, functions, and the execution policy.
5. Execute with restricted database access and bounded resources.
6. Analyze results with trusted application code.
7. Return conclusions, chart specifications, assumptions, and supporting evidence.

Generated SQL and model output are untrusted input. Read-only database access does
not independently prevent external file reads. The query policy must account for
DuckDB functions and configuration, and an output row limit does not bound query
execution cost.

LangGraph will coordinate this workflow when orchestration becomes necessary.
The initial setup contains no LLM, query validator, API, or UI implementation.

## Testing and cost

Default tests must run offline without API credentials or the full dataset.
The initial integration check validates the data dependency stack on Python 3.14.
Data loading tests will later use synthetic fixtures with hand-calculated totals,
including joins across different grains.

Live model evaluations will be explicit and bounded. Model selection and free-tier
availability will be checked during integration. Paid services require explicit
authorization.

## Decision records

See [0001: Project foundation](decisions/0001-project-foundation.md).
See [0002: Orders snapshot ingestion](decisions/0002-orders-snapshot-ingestion.md).

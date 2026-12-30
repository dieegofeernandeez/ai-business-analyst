# Components, repository structure, and deployment units

## Proposed organization

Keep one repository and one installable Python package under
`src/ai_business_analyst/`. For the initial application scope, plan three
application-owned operational units: data preparation, the backend, and the web
interface. Data preparation runs as a finite job; backend and web run as services.
Only data preparation and trusted analysis modules are implemented today.

A repository is a source-control and collaboration boundary. A Python module is
a code responsibility. A deployment unit is a runnable artifact/process with its
own configuration and lifecycle. These boundaries do not have to be one-to-one.
Several deployment units can be built from one repository and Python package.

The backend remains a modular monolith: context construction, model integration,
query policy, orchestration, and analysis cooperate through Python interfaces
inside the backend process. Separate model, validator, and analysis services are
not required by the current scope.

This document proposes deployment boundaries, not completed services, containers,
access controls, or an authorization to implement later phases.

## Operational units and contracts

| Unit | Responsibility | Inputs and outputs | Lifecycle and access |
| --- | --- | --- | --- |
| Data preparation job | Profile sources, load explicit schemas, validate relationships, publish a complete snapshot | Original CSVs → validated DuckDB artifact and evidence | Run on acquisition/update; warehouse writes; model credentials unnecessary |
| Analyst backend | Accept business questions, construct context, request model proposals, enforce SQL policy, execute controlled reads, and prepare evidence-backed responses | Request → answer, clarification, or insufficient-data response with evidence | Request-serving process; controlled read access to selected snapshot; model credentials owned here |
| Web interface | Collect questions and present responses, tables, and charts | User interaction ↔ backend API | Separate request/UI process; backend URL; no direct warehouse access or model credentials needed |

Gemini is an external dependency, not a model-serving service developed by this
project. The DuckDB snapshot is a data artifact read by the backend, not a
standalone database server deployment. Reference checks and later evaluations
are development/release jobs; they do not require a continuously running fourth
application service. Additional workers would need a demonstrated requirement.

```mermaid
flowchart LR
    S[Original CSVs] --> J[Data preparation job]
    J --> W[Validated snapshot artifact]
    W -->|selected version, controlled reads| B[Analyst backend]
    U[Web interface] -->|API requests| B
    B -->|responses and evidence| U
    B -->|model calls| G[Gemini: external dependency]
```

## Code responsibilities

Paths marked planned below do not exist yet. Introduce them incrementally with
tests, rather than creating empty directories. Shared code can serve several
commands; that does not make it an independently deployed service.

| Module boundary | Current or proposed path | Responsibility and dependencies |
| --- | --- | --- |
| Data preparation | `data/` — implemented | Source contracts, profiles, loaders, relationships, and complete snapshot build; independent of LLM, HTTP, and UI |
| Trusted analysis | `analysis/` — implemented | Fixed analytical SQL, exact result models, and reconciliation; backend may reuse it; independent of HTTP/UI and model SDK |
| Semantic context | `catalog/` — planned | Exposed schema, relationships, metric definitions, and data limitations for supported questions |
| Model integration | `llm/` — planned | Provider adapter and structured proposal/clarification/insufficient-data contracts; no direct query execution |
| Query policy and execution | `query/` — planned | Validate proposed SQL, then execute with controlled access and resource bounds; no ingestion writes |
| Workflow | `workflow/` — planned | Coordinate context, proposals, policy, execution, analysis, clarification, and bounded correction |
| API adapter | `interfaces/api/` — planned | FastAPI request/response transport calling workflow services; no independent metric definitions |
| Web adapter | `interfaces/web/` — planned | Streamlit UI and chart presentation using the backend contract; no direct DuckDB/model calls |
| Evaluation tooling | `evaluation/` — planned | Offline reference comparisons and explicitly bounded live-model checks; consumes application interfaces, not the reverse |

The fixed reference runner currently lives in `analysis/reference_questions.py`.
It remains there with its current CLI. When evaluation becomes a separate module,
move or wrap that entry point deliberately and update imports, documentation,
packaging checks, and tests. The authored insufficient-data example is not an
implemented natural-language routing component.

The existing `data/sql/staging/` and `data/sql/marts/` resource paths remain valid.
The latter contains fixed analytical queries, not physical mart tables. Physical
SQL-resource ownership can be revisited alongside a concrete module migration;
deployment separation does not require relocating working resources today.

The corresponding future layout is:

```text
src/ai_business_analyst/
  data/                   # Current: profiles, loaders, build, and SQL resources
  analysis/               # Current: trusted metrics and reference runner
  catalog/                # Planned: schema and business context
  llm/                    # Planned: model integration
  query/                  # Planned: SQL policy and bounded execution
  workflow/               # Planned: application coordination
  interfaces/
    api/                  # Planned: backend entry point
    web/                  # Planned: frontend entry point
  evaluation/             # Planned: evaluation commands
```

## Production considerations for the proposed boundaries

Repository layout alone does not provide isolation or deployment independence.
When each runtime is implemented, define its entry point, configuration,
dependencies, artifact/image, tests, and CI/deployment job. Runtime-specific
dependency separation should be introduced when those dependencies are needed;
the current lock and package stay unchanged by this proposal.

The data job should publish a new validated snapshot version. A backend release
or explicit reload procedure should select the version it serves. Do not assume
that the current local new-path builder coordinates a writer and several backend
processes, live replacement of open DuckDB files, distributed storage, or rolling
updates. Those mechanisms need a deployment design before implementation.

The frontend should call the backend contract rather than importing its database
or model implementation. The backend should own business behavior; HTTP and UI
adapters should remain thin. Model output must pass policy before execution;
read-only access is only one part of that control. Application analysis uses
trusted code, not unrestricted model-generated Python.

One repository allows coordinated changes and joint integration tests. Shared
code can justify testing/rebuilding more than one artifact. Split repositories or
services when independent ownership, release cadence, scaling, or access needs
justify the added versioning, networking, integration, and operational work.

## Current checkpoint and next increment

Data Foundation remains complete for its six-table scope with 247 tests recorded
in the latest implementation validation. This organization change adds
documentation and navigation only; no source paths, public commands, tests,
dependencies, containers, or runtime behavior were changed. The full test suite
was not rerun for this documentation change.

Next, develop model-response contracts within the proposed `llm/` boundary and
test them offline. Introduce other modules when their responsibilities are
implemented. Use [project status](project-status.md) for the active task,
[architecture](architecture.md) for system boundaries, and
[project overview](project-overview.md) for phase progress.

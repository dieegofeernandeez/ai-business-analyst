# 0001: Project foundation

- Status: Accepted for the initial setup milestone
- Date: 2026-12-22

## Context

The project is a six-week AI Engineering portfolio application developed in Ubuntu
under WSL2. It must remain understandable, inexpensive, and reproducible, while
supporting incremental work on data engineering and LLM integration.

## Decisions

1. Use a single package under `src/ai_business_analyst/`. Packaging makes imports
   explicit and allows installation and build checks without manipulating Python's
   import path. Separate services are unnecessary at the current scope.
2. Start with standard CPython 3.14.4, matching the inspected interpreter. Support
   only Python 3.14 initially. Record the patch in `.python-version` and use the
   same pin in CI. Full future-stack compatibility remains to be verified as
   dependencies are introduced.
3. Use uv 0.14.0 for environment management and locking, with its corresponding
   uv_build backend for the pure-Python package. Keep local tooling and its cache
   inside the repository and ignored by Git. Do not modify global configuration.
4. Commit `pyproject.toml` and `uv.lock`. Use bounded direct dependencies and a
   separate development group. Use locked synchronization in CI.
5. Introduce DuckDB, Pandas, and Pydantic now. Introduce LLM, orchestration, API,
   and visualization dependencies during their corresponding milestones.
6. Use Ruff for linting, formatting, and import ordering; use Pytest for meaningful
   offline tests. Begin with a data-stack integration check to validate native
   dependency interoperability on the selected Python version.
7. Add a GitHub Actions workflow with read-only repository permissions and pinned
   action revisions. Supply the official Linux x86_64 uv archive checksum because
   the pinned setup action predates the selected uv release. Local checks can be
   verified before an authorized push; hosted CI is unverified until it runs on
   GitHub.

## Consequences

- Contributors need the pinned Python and uv versions, but shell profiles and the
  system interpreter stay unchanged.
- Local commands use `./.tools/bin/uv` from the repository root. CI uses `uv` from
  the setup action.
- The exact application dependencies are recorded in the lockfile. Upgrades are
  deliberate changes requiring relevant checks.
- The supported Python range is intentionally narrow. Expand it only after tests
  demonstrate support.
- This milestone provides development tooling, not business functionality.
- Future SQL files or other package resources must be included in build checks
  when they are introduced.

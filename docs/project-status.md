# Project status

## Active milestone

Week 1: initial project setup, authorized by the user on 2026-12-22.
The setup implementation and local validation are complete.

The authorized setup includes package scaffolding, project-local uv, an isolated
environment, a dependency lock, project instructions, Ruff/Pytest configuration,
documentation, and a CI workflow. Commits and pushes require separate explicit
authorization.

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
- Pytest: one offline integration test passes on CPython 3.14.4.
- Source distribution and wheel builds pass using uv's bundled build backend.
- Archive inspection confirms that the package is present, tests are included in
  the source distribution, and local tooling, caches, and the environment are
  excluded.
- The wheel installs without dependencies into a temporary environment and its
  application package imports from outside the repository in isolated mode.
- Git ignore checks confirm that local tooling, credentials, data, and generated
  databases are ignored while future synthetic fixture paths remain trackable.
- GitHub Actions has been configured but has not run on GitHub.

The integration test also confirms that DuckDB's Pandas conversion turns decimal
values into floating-point values. Exact monetary assertions use Python `Decimal`
values obtained before DataFrame conversion.

No commits or pushes have been made.

## Outstanding questions

- Docker and VS Code WSL interoperability could not be verified during inspection.
- Dataset licensing, schema details, data quality, and metric definitions have not
  been inspected yet.
- Future LLM and interface dependency compatibility is not verified by this setup.

## Next milestone

Inspect the public Olist dataset, document its provenance and license, establish
table grain and relationships, and implement reproducible ingestion with synthetic
tests. No dataset has been downloaded during initial setup.

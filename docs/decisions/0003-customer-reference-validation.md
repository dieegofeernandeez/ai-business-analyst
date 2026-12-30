# 0003: Customer snapshots and transactional reference validation

- Status: Accepted for customer ingestion
- Date: 2026-12-30

## Context

Orders already uses full transactional replacement. Customer source profiling
confirmed unique record IDs, repeated logical IDs, no blanks, and five-digit
postal prefixes. The next table introduces references that must survive reloads
of either snapshot.

## Decisions

1. Load customers with explicit VARCHAR columns, a customer_id primary key,
   required values, and a postal-format CHECK. Do not make customer_unique_id unique.
2. Share only the repeated CSV preparation and path checks between both loaders.
   Keep each schema, insert, and transaction orchestration explicit.
3. Before commit in either loader, check for orphan orders if both tables exist.
   Roll back the target replacement on an unmatched order and retain the other table.
4. Permit either bootstrap order and report a deferred check explicitly in the
   result. Do not equate missing-table bootstrap with a successful reference check.
5. Use ingestion-time checks rather than permanent foreign keys while individual
   loaders drop and recreate snapshots. These checks do not protect manual SQL writes.
6. Require a later coordinated load design for source versions that change both
   sides together. Do not add a flag that silently bypasses reference validation.

## Consequences

- The first orders/customer business join has checked key coverage and no fan-out.
- Reloading either source keeps the relationship valid when both tables are present.
- Customer records with no order are allowed, and logical identities may repeat.
- Runtime query policy, concurrent ingestion, and coordinated version upgrades
  remain separate work.

See [customer ingestion](../customers-ingestion.md) for commands and evidence.

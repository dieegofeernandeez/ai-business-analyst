# 0005: Complete the six-table Data Foundation scope

- Status: Accepted for the authorized data-foundation completion

## Decisions

1. Load payments with required fields, a positive sequence composite key,
   nonnegative installments, and exact nonnegative DECIMAL(18,2) value. Preserve
   zeroes and open method labels. Require orders before payment loading.
2. Extend the ingestion-time graph to payments/orders in every loader. Parent
   reloads must retain referenced orders. Unused parent orders remain allowed;
   missing payment information must not be manufactured as a zero record.
3. Aggregate items and payments independently per order, then left join to all
   orders. Keep missing sums NULL; child-record counts can be known zeros.
   Compare exact cents without a tolerance and retain differences diagnostically.
4. Publish complete rebuilds only to new paths, using a private same-filesystem
   candidate and atomic hard-link creation after all connections close. Refuse
   existing targets and targets inside the source directory. Retain the prior
   individual-table transaction design for controlled reloads of this version.
5. Establish five fixed SQL examples and one explicitly authored insufficient-data
   example, with exact saved expected results. Compare outputs and definitions
   without executing SQL from expected JSON. Defer live model evaluation.
6. Close Data Foundation for the six-table initial scope after synthetic tests,
   independent CSV/Decimal reconciliation, repeat loads, complete reconstruction,
   and package checks. Remaining source tables are driven by future questions.

## Tradeoffs and limits

Permanent foreign keys would require changing the established DROP/CREATE reload
design. Ingestion-time checks preserve that workflow but do not protect manual
writes or coordinate differing source versions. Hard-link publication requires
local filesystem support; it gives atomic new-path publication without overwriting
a competing file, rather than a general database migration mechanism.

Recorded payment differences may have several causes. Exact classification makes
them visible without inferring refunds, profit, or fraud. Reference answers are
a small correctness baseline tied to this snapshot, not broad agent evaluation.

See [completion checkpoint](../data-foundation.md),
[payment ingestion](../payments-ingestion.md), and
[reconciliation](../order-reconciliation.md).

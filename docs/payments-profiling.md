# Payment records: source profiling and interpretation

## Component and learning objective

This increment belongs to Phase 1, Data Foundation. It adds a read-only payment
profiler and synthetic tests. It establishes row grain, candidate-key behavior,
numeric quality, and missing-data observations before warehouse ingestion.

The future assistant will need these definitions to generate correct SQL and
explain incomplete information. In particular, repeated payment records are
different from installments, and a missing payment record does not establish a
zero amount. The separate [payment loader](payments-ingestion.md) is now implemented. LLM
decisions remain a later phase.

## Source structure and row grain

The original `olist_order_payments_dataset.csv` has 103,886 records and five
columns. Its digest matches the [acquisition manifest](data/olist-acquisition.json).
The observed candidate key is `(order_id, payment_sequential)`: all 103,886
combinations are distinct with no blank or invalid key components in this source.

| Field | Interpretation | Current inspection rule |
| --- | --- | --- |
| `order_id` | Order referenced by the payment record | Preserve nonblank text exactly, including leading zeroes |
| `payment_sequential` | Payment-record index within the order | Positive integer, within the shared INTEGER range |
| `payment_type` | Source payment-method label | Count all nonblank labels; do not enforce a closed enumeration |
| `payment_installments` | Installment count recorded on that row | Nonnegative integer; report zero separately |
| `payment_value` | Amount recorded on that payment row | Exact nonnegative ordinary decimal, at most two fractional digits, within the shared DECIMAL(18,2) range |

These describe inspection rules. The separately implemented database schema and
transaction policy are documented in [payment ingestion](payments-ingestion.md). Integral decimal
text such as `3.0` is accepted for integer fields. Extra monetary precision,
fractional integers, scientific notation, nonfinite values, negative numbers,
and out-of-range values are counted as invalid. Nonblank text is not trimmed.

For example, the synthetic fixture has:

```text
order_id,payment_sequential,payment_type,payment_installments,payment_value
0001,1,credit_card,3,0.10
0001,2,voucher,1,0.20
0002,1,not_defined,0,0.00
0003,1,credit_card,12,10.00
```

There are four payment records for three orders. Order `0001` has two records;
its recorded amounts sum to exact `0.30`. Order `0003` has one record specifying
twelve installments. It does not contribute twelve payment rows. The file has
no payment timestamp or dated installment schedule. The profiler sums each row's
amount once; it does not multiply by the installment count.

The key uses the order and sequence together. Sequence `1` can occur in many
orders. Equivalent representations such as `1`, `01`, and `1.0` count as the same
sequence within a key. This checks typed-key conflicts without altering source
bytes. Observed uniqueness does not impose a permanent warehouse constraint.

## Reproduce the profile

From the repository root, with the original source already present:

```bash
./.tools/bin/uv run --locked python -m ai_business_analyst.data.profile_payments \
  data/raw/olist_order_payments_dataset.csv
```

The command reads the source and prints aggregate JSON. It does not open or
modify the warehouse, download data, or call an API. Other checkouts must acquire
the source separately; default tests use only synthetic fixtures.

The implementation is in
[profile_payments.py](../src/ai_business_analyst/data/profile_payments.py), with
header validation in
[payments_schema.py](../src/ai_business_analyst/data/payments_schema.py).
Numeric text rules now live in shared `numeric_contracts.py`, and `NumericProfile`
lives in `profile_types.py`, reused by commerce and payments. The existing five
saved profile outputs remain identical after that extraction.

## How to read the report

| Output | Meaning |
| --- | --- |
| `row_count` | All logical CSV records, excluding the header |
| `null_counts` | Empty or whitespace-only cells, counted separately per field |
| `order_ids` | Distinct nonblank orders and payment rows beyond each order's first row; repeats are descriptive |
| `candidate_key` | Distinct eligible order/sequence combinations and repeated rows beyond the first occurrence of each combination |
| `candidate_key_excluded_rows` | Rows with a blank order ID or blank/invalid sequence, excluded only from key counts |
| `orders_with_multiple_payment_records` | Orders occurring on more than one payment row |
| `payment_records_per_order_counts` | Distribution of payment-row counts; JSON `"2": 2382` means 2,382 orders have two rows each |
| `payment_type_counts` | Counts of nonblank source labels, including `not_defined` |
| `numbers` | Valid/invalid counts, minimum, maximum, and exact total of valid nonblank values |
| `installment_counts` | Distribution of valid installment-field values, not payment rows generated from installments |
| `zero_value_records`, `zero_installment_records` | Valid rows whose corresponding number is exactly zero |

Counts per order include every row with a nonblank order ID, even when another
field is invalid. Eligible key counts depend only on order ID and sequence, not
on the validity of the amount. Numeric blanks do not also count as invalid.
Numeric totals exclude invalid values, so always inspect quality counts before
using a total. Totals of sequence and installment fields are generic descriptive
summaries, not business payment metrics. Decimal JSON values are strings.

The header must contain all five expected fields exactly once, in any order.
UTF-8 BOMs are accepted. Wrong record widths and malformed quoted CSV records
fail; header-only input produces an empty profile. CLI source/structure errors
return exit code 2 without partial JSON.

## Findings from the acquired snapshot

The [saved profile](data/payments-profile.json) reports no blank cells, invalid
nonblank numbers, excluded key rows, or duplicate candidate keys. It observes:

| Observation | Result |
| --- | ---: |
| Payment records | 103,886 |
| Distinct orders in payments | 99,440 |
| Orders with multiple payment records | 2,961 |
| Payment rows beyond the first per order | 4,446 |
| Maximum payment records for one order | 29 |
| Installment-field range | 0–24 |
| Rows with zero installments | 2 |
| Rows with zero amount | 9 |
| Amount range | 0.00–13,664.08 |
| Total amount across all payment records and statuses | 16,008,872.12 |

The total uses source monetary units with no currency conversion. Comparisons
with the delivered-only merchandise metric require common order eligibility and
explicit treatment of freight and other differences. This source is not a full
settlement or refund ledger.

| Payment label | Records |
| --- | ---: |
| `credit_card` | 76,795 |
| `boleto` | 19,784 |
| `voucher` | 5,775 |
| `debit_card` | 1,529 |
| `not_defined` | 3 |

All three `not_defined` records and six voucher records have zero amount. The
profiler preserves these labels and values. `not_defined` is a source string,
not an empty cell. Zero-installment rows remain visible for the next contract
discussion rather than being changed to NULL or dropped.

## Independent checks and limitations

The [validation record](data/payments-profile-validation.json) records an
independent in-memory DuckDB comparison of row counts, distinct keys, per-order
distribution, methods, installments, and exact numeric summaries. It also checks
coverage against the original orders CSV:

- Every order ID in payments exists in orders: zero unmatched payment order IDs.
- One order has no payment record; its source status is `delivered`.

This coverage check is an observation about the source, not a loader constraint.
The profiler requires only the payments CSV. Missing payment information must
remain distinguishable from a recorded amount of zero in later metrics.

All nine raw CSV digests and the warehouse bytes remained unchanged. The five
earlier profile reports were regenerated and compared with saved outputs, with
no differences. No individual order IDs are included in these reports.

## Run the synthetic tests

```bash
./.tools/bin/uv run --locked pytest tests/unit/test_profile_payments.py -v
```

The 49 cases cover grain and installment interpretation, exact totals and range
boundaries, zeroes, typed-key duplicates, blank fields, invalid numbers, preserved
text, malformed sources, BOM/reordered headers, empty profiles, and CLI behavior.
They need no original dataset, warehouse, credentials, or network access.

## Subsequent completed increment

The typed payment snapshot, transactional order-reference checks, per-order
aggregations, and reference answers are now implemented and validated. The
profiling evidence above describes the earlier read-only checkpoint. See
[payment ingestion](payments-ingestion.md), [reconciliation](order-reconciliation.md),
and [Data Foundation completion](data-foundation.md) for the current state.

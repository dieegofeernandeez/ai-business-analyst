# Customer source contract and profiling

## Purpose and scope

This increment makes the customer source inspection repeatable before implementing
its typed load. It reads a CSV and emits an aggregate JSON report. It does not
access or modify the warehouse, create `staging.customers`, or check order links.

The original CSV stays in ignored `data/raw/`. The observed real-data result is
recorded in [customers-profile.json](data/customers-profile.json), and the column
definitions are in the [data dictionary](data-dictionary.md).

## Components

| Component | Responsibility |
| --- | --- |
| `customers_schema.py` | Expected five source columns and header validation. |
| `profile_customers.py` | Read-only CSV inspection, aggregate models, and CLI. |
| `profile_types.py` | Identifier summary shared by customer and order profiling. |
| `tests/fixtures/customers_small.csv` | Three synthetic records with two logical customer identifiers. |
| `tests/unit/test_profile_customers.py` | Expected counts, anomalies, malformed input, and CLI tests. |

Moving `IdentifierProfile` into a shared module does not change the order report's
fields or behavior. The existing real orders report was reproduced and compared
after the change.

## Input contract and reading

The input must contain these names exactly once, in any order:

```text
customer_id
customer_unique_id
customer_zip_code_prefix
customer_city
customer_state
```

The reader uses `utf-8-sig`, accepts an optional UTF-8 BOM, and parses logical CSV
records with the standard library. Unexpected headers, malformed quoting, and
records with the wrong number of fields fail the command. No structural errors
are silently padded or skipped.

An empty file without a header is invalid. A valid header without data produces a
zero-row profile; deciding whether to accept an empty snapshot belongs to ingestion.

## Blank cells and identifier meaning

Empty and whitespace-only cells count as nulls. Nonblank strings are compared
exactly as written, preserving leading zeroes, case, and accents. The profiler
does not trim, normalize, or rewrite source values.

`customer_id` identifies a source record. A proposed primary key must be nonblank
and unique; the profiler reports violations rather than dropping records.

`customer_unique_id` groups records associated with the same logical customer.
Repetition is expected and is not a duplicate-record error. The shared
`duplicate_rows` field means nonblank occurrences beyond the first, regardless of
whether repetition is valid for a particular identifier.

For example, one logical identifier appearing three times contributes two repeated
rows, but only one logical identifier with multiple records. Those are different
counts. Neither is automatically a repeat-purchase metric: matching orders and
choosing eligible statuses are subsequent work.

## Postal prefixes and location labels

A format-valid prefix contains exactly five ASCII digits: `[0-9]{5}`. Leading
zeroes are retained. Letters, extra spaces, other lengths, and non-ASCII digit
characters are reported as invalid nonblank values.

- Blank prefixes appear in `null_counts`, not in the invalid-prefix count.
- `length_counts` covers all nonblank prefixes, including invalid ones.
- `leading_zero_count` counts records with a format-valid prefix starting with zero.
- Format validity does not establish that a prefix exists in a postal registry or
  has a matching geolocation record.

City names and state labels are counted as written. `distinct_city_names` counts
different strings, not uniquely resolved geographic entities. State counts do not
enforce an official enumeration or normalize case.

## Observed result on 2026-12-29

| Observation | Result |
| --- | ---: |
| Source records | 99,441 |
| Distinct nonblank `customer_id` values | 99,441 |
| Repeated `customer_id` rows | 0 |
| Distinct nonblank `customer_unique_id` values | 96,096 |
| Repeated logical-identifier rows beyond first occurrences | 3,345 |
| Logical identifiers associated with multiple records | 2,997 |
| Maximum records per logical identifier | 17 |
| Blank cells across the five columns | 0 |
| Format-valid postal-prefix records | 99,441 |
| Invalid nonblank postal-prefix records | 0 |
| Records with a valid prefix starting with zero | 23,995 |
| Distinct city-name strings | 4,119 |
| Distinct state labels | 27 |

The source digest and row count agree with the acquisition manifest. Independent
in-memory DuckDB queries reconciled identifier counts, logical-identifier groups,
postal-format counts, leading zeroes, city-name counts, and state counts. No source
rows or individual identifiers are stored in the report.

## Run the profiler

From the repository root:

```bash
./.tools/bin/uv run --locked python -m ai_business_analyst.data.profile_customers \
  data/raw/olist_customers_dataset.csv
```

For a small example whose expected result can be checked manually:

```bash
./.tools/bin/uv run --locked python -m ai_business_analyst.data.profile_customers \
  tests/fixtures/customers_small.csv
```

The fixture produces three records, three distinct record IDs, two distinct
logical IDs, and two valid prefixes starting with zero. The CLI writes JSON to
standard output. It does not update the saved documentation report automatically.
Malformed input returns a nonzero exit code with a readable error.

## Tests and next increment

```bash
./.tools/bin/uv run --locked pytest tests/unit/test_profile_customers.py -v
```

The 29 synthetic cases cover expected logical repetitions, duplicate record IDs,
blank fields, leading zeroes, invalid postal formats, header validation, record
widths, BOM handling, reordered columns, empty sources, and command behavior.
The profiling increment brought the full suite to 68 passing cases. Customer
loading and reference checks now bring it to 105.

The separate [customer loader](customers-ingestion.md) now implements the typed
table and reference checks in both load paths. Postal-format and required-value
policies inform its constraints. This profiler itself remains read-only.

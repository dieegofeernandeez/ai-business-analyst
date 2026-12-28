# Olist source discovery

## Scope and evidence

Initial source discovery on 2026-12-23 used Kaggle's public metadata and
file-inventory endpoints. The source identity and listed byte total below are
publisher-reported facts from that discovery.

On 2026-12-28, source metadata still matched the recorded version and license.
The original CSVs were acquired, inventoried, and the orders file was profiled.
Local observations are recorded separately in the
[data dictionary](data-dictionary.md) and
[acquisition manifest](data/olist-acquisition.json).

The selected metadata fields are preserved in
[the metadata snapshot](data/olist-source-metadata.json). The snapshot contains no
source data rows or credentials.

## Source identity

| Field | Publisher-reported value |
| --- | --- |
| Dataset | Brazilian E-Commerce Public Dataset by Olist |
| Publisher | Olist (`olistbr`) |
| Reference | `olistbr/brazilian-ecommerce` |
| Current version at inspection | 2 |
| Last update reported by the API | 2021-10-01T19:08:27.97Z |
| License | CC BY-NC-SA 4.0 |
| Total listed file bytes | 126,186,995 |

The publisher describes approximately 100,000 anonymized orders from 2016 to 2018.
This is context from the description, not a local row count or verified date range.
The description explicitly warns that orders can contain multiple items and that
different sellers can fulfill different items.

The version above comes from the API's `currentVersionNumber` field. Historical
version references in the free-text description are not used to select a version.
Record the version actually acquired again when downloading the data.

## Verified file inventory

Kaggle returned nine files with no additional inventory page. Their reported sizes
sum to the metadata's total byte count. These are listed file sizes, not a measured
download archive size or observed row counts.

| File | Reported bytes |
| --- | ---: |
| `olist_customers_dataset.csv` | 9,033,957 |
| `olist_geolocation_dataset.csv` | 61,273,883 |
| `olist_order_items_dataset.csv` | 15,438,671 |
| `olist_order_payments_dataset.csv` | 5,777,138 |
| `olist_order_reviews_dataset.csv` | 14,451,670 |
| `olist_orders_dataset.csv` | 17,654,914 |
| `olist_products_dataset.csv` | 2,379,446 |
| `olist_sellers_dataset.csv` | 174,703 |
| `product_category_name_translation.csv` | 2,613 |

The file-inventory response did not contain column descriptions. Acquisition
subsequently established headers and record counts for all nine files. Candidate
keys, nulls, and timestamps have been profiled for orders only; relationship
cardinalities and the remaining semantic schemas are still unverified.

## Local acquisition

An explicit version-2 archive was downloaded from the public endpoint recorded in
the acquisition manifest. Its size is 44,717,580 bytes. The archive contained
exactly the nine expected CSV names with the expected uncompressed byte sizes.
Extraction checked the complete inventory before writing new files and refused
to overwrite existing originals.

The archive and CSVs remain in ignored `data/raw/`. The acquisition manifest
records local byte sizes, SHA-256 digests, CSV headers, and logical record counts.
No publisher SHA-256 was supplied, so these digests identify the local originals
rather than establish an independent publisher checksum match.

The download did not require credentials, additional Python dependencies, or paid
services. For another checkout, acquire version 2 from the recorded publisher URL,
compare its inventory with the source record, and extract to an empty raw
directory. Preserve existing originals instead of downloading over them.

## Attribution and usage

Kaggle identifies the license as
[Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International](https://creativecommons.org/licenses/by-nc-sa/4.0/).
Its terms include attribution, a noncommercial restriction, and share-alike
conditions for adaptations that are shared. Refer to the linked license for the
complete terms.

For this project:

- Retain the dataset title, Olist attribution, source URL, version, and license link.
- Preserve original CSV files in ignored `data/raw/` when acquired.
- Keep downloaded files and generated databases out of Git.
- Use independently created synthetic fixtures for default automated tests.
- Review applicable terms before publishing data or derived artifacts. Keeping
  files out of Git does not by itself establish compliance for other uses.
- Do not infer a software license for this repository from the dataset license.

Suggested source attribution:

> Data source: Brazilian E-Commerce Public Dataset by Olist, published by Olist on
> Kaggle, licensed under CC BY-NC-SA 4.0. Original source:
> https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
> License: https://creativecommons.org/licenses/by-nc-sa/4.0/

## Inspection sequence

Acquisition, file structure checks, and orders profiling are complete. The
remaining work includes semantic profiling of the other files, relationship
checks, and typed ingestion.

1. Acquire the original files from the publisher and record the acquired version.
2. Compare the extracted file inventory with the source record. Preserve originals.
3. Inspect CSV headers, encoding, delimiters, and row counts.
4. Establish each table's grain: what a single row represents.
5. Test candidate keys for nulls and duplicates before declaring constraints.
6. Measure relationship cardinalities and unmatched references before designing
   analytical joins.
7. Inspect monetary and timestamp fields before selecting explicit database types.
8. Document findings in a data dictionary, then implement the initial typed load
   with synthetic integration tests.

Questions to answer include whether customer records identify people or
order-specific records, how payment records relate to orders, and whether reviews
or geographic prefixes have multiple records. These are inspection questions, not
verified schema claims.

## Why grain matters

Consider a synthetic order with two item rows and two payment rows. Joining both
tables directly on the order identifier produces four rows. Summing payment
amounts after that join counts each payment twice.

Documenting grain and checking cardinalities prevents an apparently valid SQL
query from returning an inflated business metric. Later transformations should
combine data at the grain required by the metric.

## Primary references

- [Dataset page](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
- [Public dataset metadata](https://www.kaggle.com/api/v1/datasets/view/olistbr/brazilian-ecommerce)
- [Public file inventory](https://www.kaggle.com/api/v1/datasets/list/olistbr/brazilian-ecommerce)
- [License deed](https://creativecommons.org/licenses/by-nc-sa/4.0/)

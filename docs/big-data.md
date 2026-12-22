# Big data: terabytes and petabytes

PrivacyHawk reads a sample of each table by default (1,000 rows). That finds which columns hold personal data
quickly, even across thousands of tables. For exact counts on very large tables, there are five switches.
All of them are read-only, and none of them sends data anywhere.

| Switch | Plan | What it does |
|---|---|---|
| `sampling = "random"` | Free | Takes a random sample instead of the first rows. SQL sources use their own random order (Snowflake `SAMPLE`), Spark uses `sample()`; files use a reservoir over the first 50 x N rows. |
| `workers = 8` | Free | Scans up to 8 tables at the same time. Results come out in the same order as a one-at-a-time scan. |
| `--distributed` | Pro | Spark tables (`spark:db.table`) are counted on the cluster, partition by partition. Only small counts come back to the driver, so you get exact counts for every row. Keep-until checks, salted matching and data-request searches run on the cluster too. |
| `--pushdown` | Pro | Snowflake, BigQuery, Redshift, Postgres, Databricks SQL and MySQL tables are counted inside the warehouse with one SQL query per table (shapes and counts only). Check digits are confirmed on a random sample, so these counts are estimates, and the report says so. On BigQuery this runs a billed query. |
| `--incremental` | Pro | A table that has not changed since the last scan is not read again. A Spark table that only gained partitions is counted on the new partitions alone. A SQL table with a watermark column is counted on its new rows alone. |

```toml
sampling = "random"
workers = 8

[scale]                       # Pro
distributed = true
pushdown = true
incremental = true
[scale.watermarks]
"crm.public.customers" = "updated_at"
```

What is kept between incremental scans: counts per column and masked examples, in
`~/.privacyhawk/scan-state.json` (readable only by you). Raw values are never kept.

## Running on a cluster

Install PrivacyHawk (and Pro) on the cluster as a library, so the executors can import it, then run the scan
from a notebook or `spark-submit` with `spark:` targets:

```
pip install privacyhawk privacyhawk_pro-*.whl
privacyhawk scan spark:sales.* --distributed --incremental --out report
```

## What was tested

- Unit and integration tests: distributed counts on a local Spark (exact counts, keep-until checks, a run that
  reads only new partitions), pushdown with DuckDB standing in for the warehouse, incremental scans on files.
- Benchmark, Dec 22 2026: 20 million rows (2.3 GB of uncompressed Parquet, 7 columns, partitioned by year) on
  one 4-core machine with a local Spark:

| Mode | Time | What it found |
|---|---|---|
| Sample, first 1,000 rows (free) | 3.6 s | the same columns: email, PAN, mobile number |
| Sample, random 1,000 rows (free) | 4.4 s | the same columns |
| Sample plus keep-until check on one machine | over 10 min, stopped | the check reads every row through the driver |
| `--distributed`, every row, with keep-until check | 11 min | exact: 10,000,000 emails, 4,000,000 PANs, 6,666,667 mobiles; 9,250,000 of 20,000,000 rows past keep-until, all matching the generated data |
| `--distributed --incremental`, nothing changed | 78 s | the same counts, reused; only the keep-until check ran again |

  That is about 30,000 rows a second on 4 cores; on a cluster it grows with the number of cores.
- Not tested yet: a real multi-node cluster, real Snowflake, BigQuery, Redshift or Databricks SQL, and
  terabyte-scale data. The SQL each warehouse gets is generated per dialect and checked in tests, but has
  not run against those warehouses.

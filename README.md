# PrivacyHawk

[Website](https://chetan864.github.io/privacyhawk/) · [Demo](https://chetan864.github.io/privacyhawk/demo.html) · [Guides](https://chetan864.github.io/privacyhawk/docs/walkthrough.html) · [Runbooks](https://chetan864.github.io/privacyhawk/docs/runbooks/) · [Plans](https://chetan864.github.io/privacyhawk/#plans)

**Features:** [Sample report](https://chetan864.github.io/privacyhawk/sample-report.html) · [PrivacyHawk Gate: idle office PCs for your Spark jobs](https://chetan864.github.io/privacyhawk/gate/) · [the Gate agent](https://chetan864.github.io/privacyhawk/gate/#agent)

**Know where your personal data lives, and what to fix first.**

You get a masked map of every personal-data field across your systems, what each one means under DPDP or GDPR, a suggested fix for each, and a one-page summary your board can read. Your data never leaves your machine.

- **India:** DPDP fines go up to ₹250 crore, and most firms don't know where their personal data lives.
- **Global:** GDPR fines go up to €20 million or 4% of worldwide yearly revenue, whichever is higher, and most
  firms can't say where their personal data lives.

PrivacyHawk scans your databases, warehouses, NoSQL stores, cloud buckets and files, and builds a map of where
personal data lives, law by law. It runs on your own machine, reads only, and never sends anything anywhere.
It helps your compliance work; it is not legal advice and does not by itself make you compliant.

**Suggests, never enforces; you stay in control.** Every finding comes with a suggested fix, its reason and a
script to review. PrivacyHawk changes nothing in your systems unless you choose to apply a fix. Alerts, purges,
scheduled scans and one-click fixes are all off until you switch them on.

**Your data stays with you.** PrivacyHawk runs on your machine and stores no customer data anywhere else: no
telemetry, no licence calls home, no cloud. Reports, the audit log, the matching salt and your feedback stay on
your machine. Anything that leaves it is something you switched on, going where you chose (your own Slack, a file
you email), and holds masked or hashed values only.

<sub>Sources: DPDP Act 2023, Schedule (penalty up to ₹250 crore), summarised in
[India Briefing, May 2026](https://www.india-briefing.com/news/india-dpdp-compliance-timeline-enforcement-2026-27-44740.html/);
GDPR Article 83(5), per the
[European Commission](https://commission.europa.eu/law/law-topic/data-protection/rules-business-and-organisations/enforcement-and-sanctions/sanctions/what-if-my-companyorganisation-fails-comply-data-protection-rules_en).</sub>

## What it does

- **Local / Global / Both switch.** Local is India (DPDP): Aadhaar, PAN, mobile, UPI ID, GSTIN, voter ID,
  passport, IFSC. Global packs: EU (IBAN, phone), US (SSN, phone), UK (NI and NHS numbers), Singapore (NRIC).
  Email, cards, names, birth dates and addresses count for both. Every column in the report is labelled Local,
  Global or Both, with buttons to filter.
- **Checks, not just patterns.** Aadhaar must pass its Verhoeff check, cards Luhn, IBAN mod-97, and GSTIN, NHS
  and NRIC their check digits. A column of account numbers where 1 in 10 pass by chance is not called Aadhaar.
- **Health data.** Helps find health data: India's ABHA number and ABHA address, US NPI (Luhn checked), dotted
  ICD-10 diagnosis codes, health words in free-text notes (a word list, no AI), and columns named like a
  medical record, patient ID or diagnosis. Values are masked in every report; Enterprise maps them to HIPAA,
  GDPR special categories and DPDP. It helps you find the data; it doesn't make you HIPAA compliant.
- **Free text and nested documents.** Finds Aadhaar numbers and phones typed into support notes, and fields deep
  inside JSON documents (`kyc.pan`, `contact.email`).
- **Children's data.** Birth dates under 18 are flagged (DPDP needs verifiable parental consent).
- **Keep-until rules.** Lists rows past the date you set. It never deletes anything.
- **A suggested fix for every finding.** Mask, tokenise, encrypt, minimise, redact or erase, with the DPDP or
  GDPR reason and a review-only SQL and PySpark script in `fix-scripts/`. Never run by PrivacyHawk.
- **Plain English on top.** A red/amber/green summary and a risk score with its working shown, then the detail;
  plus `summary.html`, one page for leaders (print it to PDF).
- **An app for people who don't use a command line.** `privacyhawk app` opens a guided first scan in your
  browser, on your computer only.
- **Private by design.** Offline, no AI model, masked values only (`XXXX XXXX 0124`), and passwords, tokens and
  query strings never reach a report. Report folders are readable by their owner only, and
  `privacyhawk purge --older-than 30` removes old ones when you ask.

## Try it

```
pip install privacyhawk
privacyhawk demo        # invented sample data, then a scan: open privacyhawk-demo-report/report.html
privacyhawk app         # the same, step by step in your browser
```

Guides: [walkthrough](docs/walkthrough.md) · [runbook for each source](docs/runbooks/index.md) ·
[troubleshooting](docs/troubleshooting.md) · [fix guide](docs/fixes.md) · [plans](docs/plans.md) · [big data](docs/big-data.md) ·
[terms and refunds](docs/legal/README.md) · [sample report](docs/sample-report/report.html)

## Free, Pro and Enterprise

The free core here is Apache-2.0. Pro and Enterprise are separate plug-in packages on the same core, switched on
by an offline licence key: Pro adds source tracking (where each identifier travels, from value matching and
lineage records), the audit log, diffs, the triage dashboard, alerts, data-request and breach tools; Enterprise
adds regulator mapping as drop-in packs that follow the Local / Global / Both switch (India: DPDP, RBI, SEBI, IRDAI; EU: GDPR, DORA; US: CCPA/CPRA, GLBA, HIPAA; UK: UK GDPR, FCA; Singapore: PDPA, MAS; PCI DSS everywhere; guidance, not legal advice), opt-in one-click fixes, evidence packs, policy packs and teams.
Pro is $399 a month or $3,990 a year; Enterprise is from $15,000 a year, with a 60-day pilot at $2,500 (US dollars,
exclusive of tax). See [plans](docs/plans.md).

### New: PrivacyHawk Gate (early access)

**Cut your Spark bill without breaking a data rule.** Gate reads your Spark logs and shows which jobs must stay in your
data center because of a contract or privacy rule, which could run on your own office PCs while they sit idle, and what
moving them would save at your prices.

- Pro includes the savings dashboard and the country check. Nothing is installed on office PCs.
- Enterprise adds the agent that lends idle PCs and the runner that sends allowed jobs to them. That part is at pilot
  stage: tested with real Spark jobs on Windows, Mac and Linux machines, not yet in a customer's office.
- Gate isn't in this package. During early access we send it by email on request: chetan.vs9202@gmail.com.

[See a sample with invented data and try your own numbers](https://chetan864.github.io/privacyhawk/gate/).

## Scan

```
privacyhawk scan ./exports --region local
privacyhawk scan "postgresql://reader@db.internal:5432/crm" --region both --global-packs eu,uk
privacyhawk scan "s3://my-bucket/exports/?region=ap-south-1" -c privacyhawk.toml --fail-on high
privacyhawk plugins     # every reader, writer and pack plugged in
```

Output in `privacyhawk-report/`: `report.html`, `summary.html`, `data-map.csv`, `report.json`,
`past-keep-until.csv` and `fix-scripts/`.
Credentials come from the URL or the usual environment variables and SDK sign-in chains; use a read-only
database user. Install only the drivers you need: `pip install "privacyhawk[mysql,s3]"`, or `[all]`.

## How sure is each finding?

Every finding carries a likelihood on the five-step scale Google's Sensitive Data Protection uses:
VERY_UNLIKELY, UNLIKELY, POSSIBLE, LIKELY, VERY_LIKELY. Like Google's hotword rules, the words
around a match move it: in a table that's the column's own name. A 12-digit number in
`customer_aadhaar_no` goes one step up; the same number in `order_ref` goes one step down.

The likelihood is in the report, `data-map.csv` (last column) and `scan.json`, with the reason.
It never drops a finding and never changes your data, so you decide what to look at first.

## Where it reads

"Tested" means run in PrivacyHawk's test suite against a real local copy of the product (a container,
emulator or the open-source engine) or, where none exists, a stand-in that answers the vendor's documented API.
No reader has yet been run against a live cloud account. Five readers are **beta**: Snowflake, BigQuery,
Databricks, Synapse/Fabric and Firestore. They are built to the vendor's documented APIs and pass their tests,
but until they've run against a real account, try them on a small schema first and tell us what you see.

| Source | Target | Extra | Tested against |
|---|---|---|---|
| PostgreSQL, Amazon RDS/Aurora PostgreSQL, Azure Database for PostgreSQL, Cloud SQL, AlloyDB, Supabase, Neon | `postgresql://` | `postgres` | PostgreSQL 16 |
| MySQL, MariaDB, Amazon RDS/Aurora MySQL, Azure Database for MySQL, Cloud SQL for MySQL | `mysql://` | `mysql` | MySQL 8.4 container (read-only enforced) |
| SQL Server, Azure SQL Database / Managed Instance, Amazon RDS for SQL Server | `sqlserver://` | `sqlserver` | SQL Server 2022 container |
| Azure Synapse SQL, Microsoft Fabric warehouse (Entra sign-in via ODBC 18) **(beta)** | `synapse://`, `fabric://` | `fabric` | Its T-SQL run on SQL Server 2022; ODBC connection string checked; Entra sign-in not tested |
| Oracle Database, Amazon RDS for Oracle, Oracle Autonomous Database (`?config_dir=` wallet) | `oracle://` | `oracle` | Oracle 23ai Free container (wallet path not tested) |
| Snowflake **(beta)** | `snowflake://user@account/db?warehouse=WH` | `snowflake` | fakesnow (Snowflake's connector API on DuckDB) |
| Amazon Redshift | `redshift://` | `redshift` | Reader run against PostgreSQL (same protocol); real Redshift not tested |
| Databricks SQL warehouse, Unity Catalog **(beta)** | `databricks://host/sql/1.0/warehouses/ID` | `databricks` | Contract test: connection settings and SQL checked against a recording stand-in |
| Google BigQuery (free table reads, no query cost; views skipped) **(beta)** | `bigquery://project/dataset` | `bigquery` | Real client against a local server with BigQuery's documented responses; checks no query is sent |
| SQLite | file or `sqlite:///` | - | yes |
| MongoDB, Atlas, Amazon DocumentDB, Cosmos DB for MongoDB | `mongodb://`, `mongodb+srv://` | `mongodb` | MongoDB 7 container |
| Amazon DynamoDB | `dynamodb://region/table` | `dynamodb` | moto (AWS mock) |
| Cassandra, ScyllaDB, Astra, Amazon Keyspaces | `cassandra://` | `cassandra` | Cassandra 4.1 container |
| Elasticsearch 7-9, Elastic Cloud | `elasticsearch://` | - | Elasticsearch 8.15 container |
| OpenSearch, Amazon OpenSearch Service | `opensearch://` | - | OpenSearch 2.17 container |
| Redis, Valkey, ElastiCache, Azure Cache | `redis://`, `rediss://` | `redis` | Redis 7 |
| Azure Cosmos DB (NoSQL API) | `cosmos://account.documents.azure.com/db` | `cosmos` | Cosmos DB emulator (vNext) |
| Google Firestore **(beta)** | `firestore://project` | `firestore` | Firestore emulator |
| Amazon S3 | `s3://bucket/prefix` | `s3` | moto (AWS mock) |
| S3-compatible: Cloudflare R2, Oracle Cloud Object Storage, MinIO, Wasabi, DigitalOcean Spaces, Backblaze B2, IBM COS, Indian clouds with S3-compatible storage | `s3://bucket/prefix?endpoint=https://...` | `s3` | custom-endpoint path tested with moto |
| Azure Blob Storage, ADLS Gen2 | `az://account/container/prefix`, `abfss://container@account.dfs.core.windows.net/prefix` | `azure` | Azurite emulator |
| Google Cloud Storage | `gs://bucket/prefix` | `gcs` | fake-gcs-server |
| Delta Lake (local, S3, ADLS, GCS) | Delta folder or `delta:s3://...` | `delta` | delta-rs, local |
| Spark catalog: Hive metastore, Unity Catalog, Glue (inside Databricks, EMR, Synapse) | `spark:db.table`, `spark:db.*` | `spark` | Spark 3.5 local |
| CSV, TSV, JSON, JSONL, Excel, Parquet, and folders of them | path | `excel`, `parquet` | yes |

Cloud storage readers list the bucket, download a sample of each data file into a private temp folder that is
deleted on exit, and hand it to the file readers. Options: `?max_files=200`, `?sample_mb=16`, `?full=1`.

**Clouds covered:** AWS, Azure, Google Cloud and Oracle Cloud through the readers above; every other cloud
through its managed Postgres, MySQL, SQL Server or MongoDB service or its S3-compatible storage.

## Built like lego

```
   readers ──► Table ──┐                       ┌──► writers (html, csv, json, keep-until, yours)
 (26 + yours)          │                       │
                       ▼                       │
 country packs ──► registry ──► scanner ──► ScanResult
 (JSON files)          ▲       (core: knows only interfaces)
 detectors + checks ───┘
```

Every block meets the others only through `privacyhawk.model` (Table, Finding, ScanResult and the Reader,
Detector and Writer interfaces). The scanner never imports a concrete reader, writer or pack; the tests check that.
Plug-ins can also add scan options, commands, report sections and summary cards, and run at two hooks
(`after_scan`, `after_write`): that is how Pro and Enterprise plug in without changing the core.

**Add a reader or writer from your own package**, with no change to PrivacyHawk:

```toml
# your package's pyproject.toml
[project.entry-points."privacyhawk.plugins"]
myerp = "myerp_privacyhawk:register"
```

```python
def register(registry):
    registry.add_reader(MyErpReader())   # name, priority, can_open(target), open(target, open_any)
    registry.add_check("cpf", cpf_ok)    # check-digit functions that pack files can name
```

**Add a country with a JSON file**, no code. Drop it in a folder and pass `--packs-dir`, set `pack_dirs` in
`privacyhawk.toml`, or set `PRIVACYHAWK_PACKS`. Packs are checked on load and refused whole if anything is wrong.

```json
{
  "id": "br", "scope": "global", "law": "Brazil: LGPD",
  "detectors": ["email", "cpf"], "hints": ["person_name", "dob"],
  "new_detectors": [{"id": "cpf", "label": "Brazil CPF", "sensitivity": "high",
                     "pattern": "(?<!\\d)\\d{3}\\.\\d{3}\\.\\d{3}-\\d{2}(?!\\d)", "check": "cpf"}],
  "retention_note": "Eliminate data once its purpose ends.",
  "tagline": "LGPD fines go up to R$50 million per violation."
}
```

## Settings (privacyhawk.toml)

```toml
region = "both"                     # local | global | both
global_packs = ["eu", "us", "uk"]   # eu, us, uk, sg, or your own
sample_rows = 1000
pack_dirs = ["packs"]

[[columns]]                         # a column it can't recognise by itself
table = "customers"
column = "customer_ref"
treat_as = "phone_in"

[[skip]]
table = "*"
column = "order_id"

[[retention]]
table = "customers"
date_column = "last_active"
keep_days = 1095
key_column = "customer_id"
why = "Erase after 3 years of inactivity"
```

## Use it from your own systems (API)

```
privacyhawk api --source crm=./exports/crm
```

This starts an open API on your own computer and prints its token. From any language:

```
curl http://127.0.0.1:8707/v1/check-text \
  -H "Authorization: Bearer YOUR-TOKEN" -H "Content-Type: application/json" \
  -d '{"text": "Call me on 98765 43210 or asha@example.in", "region": "both"}'
```

It listens only on your computer unless you choose otherwise. `/openapi.json` describes every call. With `--keys` each app gets
its own token, allowed calls, speed limit and end date. Long work can run in the background: send `Prefer: respond-async`.
[All the calls, a beginner guide and a runbook](https://chetan864.github.io/api.html#privacyhawk)

## Limits in 0.2

- Recognises columns from the first `sample_rows` rows of each table (not a random sample).
- Names, addresses and birth dates are found by column name, not by value.
- Keep-until counts on cloud text files cover the sampled bytes unless you add `?full=1`.

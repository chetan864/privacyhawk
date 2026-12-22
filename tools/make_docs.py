"""Writes docs/runbooks/*.md and docs/fixes.md from the code, so the guides match what PrivacyHawk does.
Run: python tools/make_docs.py"""
from pathlib import Path

from privacyhawk.remediation import FIXES, WHY

DOCS = Path(__file__).resolve().parents[1] / "docs"

RO = "Give PrivacyHawk its own account that can only read. It never writes, and the reader also opens a read-only session where the database supports one."
R = [
 ("files", "Files and folders (CSV, Excel, JSON, Parquet, SQLite)", "", "/data/exports  or  customers.xlsx", [],
  "Run PrivacyHawk as a user that can read the folder. Nothing is written beside your files.",
  ["`excel` and `parquet` extras for those formats", "Hidden files and folders (starting with a dot) are skipped"]),
 ("postgres", "PostgreSQL (and RDS, Aurora, Azure, Cloud SQL, AlloyDB, Supabase, Neon)", "postgres",
  "postgresql://privacyhawk@db.internal:5432/crm?sslmode=require",
  ["CREATE ROLE privacyhawk LOGIN PASSWORD '...';", "GRANT CONNECT ON DATABASE crm TO privacyhawk;",
   "GRANT USAGE ON SCHEMA public TO privacyhawk;", "GRANT SELECT ON ALL TABLES IN SCHEMA public TO privacyhawk;",
   "ALTER ROLE privacyhawk SET default_transaction_read_only = on;"], RO,
  ["Password: in the address, or a ~/.pgpass file", "Pro lineage: add the same URL with --lineage to read views and foreign keys"]),
 ("mysql", "MySQL, MariaDB (and RDS/Aurora MySQL, Azure, Cloud SQL, TiDB)", "mysql",
  "mysql://privacyhawk@db.internal:3306/crm", ["CREATE USER 'privacyhawk'@'%' IDENTIFIED BY '...';",
  "GRANT SELECT, SHOW VIEW ON crm.* TO 'privacyhawk'@'%';"], RO,
  ["Password: in the address or MYSQL_PASSWORD", "TLS: ?ssl_ca=/path/ca.pem", "Pro lineage: --lineage with the same URL (needs MySQL 8.0.13+)"]),
 ("sqlserver", "SQL Server, Azure SQL Database and Managed Instance, RDS for SQL Server", "sqlserver",
  "sqlserver://privacyhawk@db.internal:1433/crm", ["CREATE LOGIN privacyhawk WITH PASSWORD = '...';",
  "USE crm; CREATE USER privacyhawk FOR LOGIN privacyhawk;", "ALTER ROLE db_datareader ADD MEMBER privacyhawk;",
  "GRANT VIEW DEFINITION TO privacyhawk;  -- for Pro lineage of views"], RO, ["Password: in the address or MSSQL_PASSWORD"]),
 ("fabric", "Azure Synapse SQL and Microsoft Fabric warehouse", "fabric", "fabric://xyz.datawarehouse.fabric.microsoft.com/Sales",
  ["Give the Entra user or service principal the Viewer role on the workspace, or db_datareader on the database."],
  "Signs in with Microsoft Entra (ActiveDirectoryDefault: your az login, a managed identity or environment variables) and opens the connection with ApplicationIntent=ReadOnly.",
  ["Needs Microsoft ODBC Driver 18 for SQL Server installed", "Use synapse://host/db for Synapse; ?authentication=ActiveDirectoryInteractive to sign in in a browser",
   "Tested: the T-SQL on SQL Server 2022 and the connection string; Entra sign-in itself not yet tested"]),
 ("oracle", "Oracle Database, RDS for Oracle, Autonomous Database", "oracle",
  "oracle://privacyhawk@db.internal:1521/ORCLPDB1", ["CREATE USER privacyhawk IDENTIFIED BY \"...\";",
  "GRANT CREATE SESSION TO privacyhawk;", "GRANT SELECT ANY TABLE TO privacyhawk;  -- or SELECT on each schema's tables"], RO,
  ["Autonomous Database: add ?config_dir=/path/to/wallet", "Thin mode: no Oracle client needed"]),
 ("snowflake", "Snowflake", "snowflake", "snowflake://PRIVACYHAWK@xy12345.ap-south-1.aws/SALES?warehouse=READ_WH&role=PRIVACYHAWK_RO",
  ["CREATE ROLE privacyhawk_ro;", "GRANT USAGE ON WAREHOUSE read_wh TO ROLE privacyhawk_ro;",
   "GRANT USAGE ON DATABASE sales TO ROLE privacyhawk_ro;", "GRANT USAGE ON ALL SCHEMAS IN DATABASE sales TO ROLE privacyhawk_ro;",
   "GRANT SELECT ON ALL TABLES IN DATABASE sales TO ROLE privacyhawk_ro;",
   "GRANT IMPORTED PRIVILEGES ON DATABASE snowflake TO ROLE privacyhawk_ro;  -- only for Pro lineage"], RO,
  ["Password in SNOWFLAKE_PASSWORD, or ?authenticator=externalbrowser", "Pro lineage: --lineage snowflake-lineage://user@account?warehouse=WH reads ACCESS_HISTORY (Enterprise edition) and OBJECT_DEPENDENCIES",
   "Tested on fakesnow; not yet on a live account"]),
 ("redshift", "Amazon Redshift", "redshift", "redshift://privacyhawk@cluster.abc.ap-south-1.redshift.amazonaws.com:5439/dev",
  ["CREATE USER privacyhawk PASSWORD '...';", "GRANT USAGE ON SCHEMA public TO privacyhawk;", "GRANT SELECT ON ALL TABLES IN SCHEMA public TO privacyhawk;"], RO,
  ["Tested through the Postgres protocol, not on Redshift itself"]),
 ("databricks", "Databricks SQL warehouse and Unity Catalog", "databricks", "databricks://adb-123.azuredatabricks.net/sql/1.0/warehouses/abc123?catalog=main",
  ["GRANT USE CATALOG ON CATALOG main TO `privacyhawk`;", "GRANT USE SCHEMA ON CATALOG main TO `privacyhawk`;",
   "GRANT SELECT ON CATALOG main TO `privacyhawk`;", "-- Pro lineage: GRANT SELECT ON system.access.table_lineage and column_lineage"],
  "Use a personal access token or service principal token with only these grants, in DATABRICKS_TOKEN.",
  ["Pro lineage: --lineage unity://host/sql/1.0/warehouses/ID?days=30", "Tested with a recording stand-in; not yet on a live workspace"]),
 ("bigquery", "Google BigQuery", "bigquery", "bigquery://my-project/crm_dataset",
  ["Grant the service account roles/bigquery.dataViewer on the dataset (and roles/bigquery.readSessionUser is not needed)."],
  "Reads tables with tabledata.list, which BigQuery doesn't bill as a query. Views are skipped (reading them would run a query).",
  ["Sign-in: gcloud auth application-default login, or GOOGLE_APPLICATION_CREDENTIALS", "Pro lineage: --lineage bigquery-lineage://project?region=asia-south1 runs one small billed query on INFORMATION_SCHEMA.JOBS (needs roles/bigquery.resourceViewer)",
   "Tested with the real client against BigQuery's documented responses"]),
 ("mongodb", "MongoDB, Atlas, DocumentDB, Cosmos DB for MongoDB", "mongodb", "mongodb+srv://privacyhawk@cluster0.abcd.mongodb.net/app",
  ["db.createUser({user: 'privacyhawk', pwd: '...', roles: [{role: 'read', db: 'app'}]})"], RO, ["Nested fields are flattened (customer.address.city)"]),
 ("dynamodb", "Amazon DynamoDB", "dynamodb", "dynamodb://ap-south-1", ["IAM: dynamodb:ListTables, dynamodb:DescribeTable, dynamodb:Scan (on the tables to scan)"],
  "Use an IAM role or user with only these read actions.", ["Reads a limited Scan per table"]),
 ("cassandra", "Apache Cassandra, ScyllaDB, Amazon Keyspaces", "cassandra", "cassandra://privacyhawk@10.0.0.5:9042/app",
  ["CREATE ROLE privacyhawk WITH PASSWORD = '...' AND LOGIN = true;", "GRANT SELECT ON KEYSPACE app TO privacyhawk;"], RO, []),
 ("search", "Elasticsearch and OpenSearch", "", "elasticsearch://privacyhawk@es.internal:9200/customers-*",
  ["A role with read and view_index_metadata on the indices to scan."], RO, ["Plain REST, works with Elasticsearch 7-9 and OpenSearch"]),
 ("redis", "Redis, Valkey, ElastiCache", "redis", "redis://privacyhawk@cache.internal:6379/0",
  ["ACL SETUSER privacyhawk on >... ~* +@read -@write"], RO, ["Samples keys with SCAN; never runs KEYS *"]),
 ("cosmos", "Azure Cosmos DB (NoSQL API)", "cosmos", "cosmos://account.documents.azure.com/appdb", ["Use a read-only key or the Cosmos DB Built-in Data Reader role."], RO, []),
 ("firestore", "Google Firestore", "firestore", "firestore://my-project?collections=users,orders",
  ["Grant roles/datastore.viewer to the service account."], RO, ["Tested on the Firestore emulator"]),
 ("s3", "Amazon S3 and S3-compatible stores (R2, MinIO, Wasabi, Oracle Cloud)", "s3", "s3://bucket/exports/?max_files=200",
  ["IAM: s3:ListBucket and s3:GetObject on the bucket and prefix", "S3-compatible: add ?endpoint=https://..."],
  "Downloads a sample of each file into a private temporary folder that is deleted when the scan ends.", ["Pro: the data-outside-India check reads the bucket's region"]),
 ("azure", "Azure Blob Storage and ADLS Gen2", "azure", "az://account/container/prefix  or  abfss://container@account.dfs.core.windows.net/prefix",
  ["Assign Storage Blob Data Reader on the container."], "Signs in with DefaultAzureCredential (az login, managed identity).", []),
 ("gcs", "Google Cloud Storage", "gcs", "gs://bucket/prefix", ["Grant roles/storage.objectViewer on the bucket."], "Uses your Google sign-in.", []),
 ("lakehouse", "Delta Lake and Spark tables (Hive, Unity, Glue catalogs)", "delta / spark", "delta:/lake/customers  or  spark:crm.customers",
  ["Read access to the table's storage, or SELECT in the catalog."], RO, ["Spark: runs in your Spark session; no data is written"]),
]


def runbooks():
    d = DOCS / "runbooks"
    d.mkdir(parents=True, exist_ok=True)
    idx = ["# Runbooks: one per source", "",
           "Each runbook gives the address format, the extra to install, and how to set up an account that can only read.",
           "", "| Source | Extra | Runbook |", "|---|---|---|"]
    for key, title, extra, url, grants, note, tips in R:
        lines = [f"# {title}", "", "## 1. Install", "", "```", f"pip install \"privacyhawk[{extra}]\"" if extra and "/" not in extra
                 else ("pip install \"privacyhawk[delta,spark]\"" if key == "lakehouse" else "pip install privacyhawk"), "```", "",
                 "## 2. Make a read-only account", "", note, ""]
        if grants:
            lines += ["```"] + grants + ["```", ""]
        lines += ["## 3. Scan", "", "```", f"privacyhawk scan \"{url.split('  or  ')[0]}\"", "```", ""]
        if "  or  " in url:
            lines += [f"Also accepted: `{url.split('  or  ')[1]}`", ""]
        if tips:
            lines += ["## Notes", ""] + [f"- {t}" for t in tips] + [""]
        lines += ["If something fails, see [troubleshooting](../troubleshooting.md).", ""]
        (d / f"{key}.md").write_text("\n".join(lines), encoding="utf-8")
        idx.append(f"| {title} | `{extra or '-'}` | [{key}]({key}.md) |")
    (d / "index.md").write_text("\n".join(idx) + "\n", encoding="utf-8")


def fixes():
    lines = ["# Fix guide", "",
             "PrivacyHawk suggests a fix for every finding, with the reason and a script to review. It never runs the",
             "script. A fix is applied only if you choose to: run the script yourself after testing it on a copy, or, on",
             "Enterprise, opt in to one-click fixes (preview, named approver, backup, undo, audit entry).", "",
             "These notes are guidance to support your compliance work, not legal advice.", "",
             "## What each fix means", "",
             "- **Mask**: hide all but the last few characters. Reversible only from a backup.",
             "- **Tokenize**: replace the value with a token (a salted hash or your vault's token). Keep the salt or vault key in your secrets store.",
             "- **Encrypt**: column or storage encryption with keys in your KMS.",
             "- **Minimise**: keep less: drop the column, or store an age band or city instead.",
             "- **Redact**: remove identifiers written inside free text.",
             "- **Restrict**: limit who can read it.",
             "- **Erase** (keep-until): delete or anonymise rows past their keep-until date, once no legal hold applies.", "",
             "## Why: the law behind each fix", ""]
    for fam, title in (("DPDP", "India (DPDP)"), ("GDPR", "EU and UK (GDPR)"), ("other", "Other laws")):
        lines += [f"### {title}", ""] + [f"- **{k if k != '_' else 'security'}**: {v}" for k, v in WHY[fam].items()] + [""]
    lines += ["## By kind of data", ""]
    for kind, f in sorted(FIXES.items()):
        lines += [f'<a id="{kind}"></a>', f"### {kind}", "", f"**Suggested fix ({f['action']})**: {f['fix']}", ""]
        if f.get("extra"):
            lines += [f["extra"], ""]
    lines += ['<a id="retention"></a>', "### retention (keep-until)", "",
              "**Suggested fix (erase)**: Erase or anonymise rows past their keep-until date after checking no legal hold "
              "applies. Drop any backup you take once checked, or the erased rows live on in it.", ""]
    (DOCS / "fixes.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    runbooks()
    fixes()
    print("docs written")

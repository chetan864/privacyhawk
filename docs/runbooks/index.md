# Runbooks: one per source

Each runbook gives the address format, the extra to install, and how to set up an account that can only read.

| Source | Extra | Runbook |
|---|---|---|
| Files and folders (CSV, Excel, JSON, Parquet, SQLite) | `-` | [files](files.md) |
| PostgreSQL (and RDS, Aurora, Azure, Cloud SQL, AlloyDB, Supabase, Neon) | `postgres` | [postgres](postgres.md) |
| MySQL, MariaDB (and RDS/Aurora MySQL, Azure, Cloud SQL, TiDB) | `mysql` | [mysql](mysql.md) |
| SQL Server, Azure SQL Database and Managed Instance, RDS for SQL Server | `sqlserver` | [sqlserver](sqlserver.md) |
| Azure Synapse SQL and Microsoft Fabric warehouse | `fabric` | [fabric](fabric.md) |
| Oracle Database, RDS for Oracle, Autonomous Database | `oracle` | [oracle](oracle.md) |
| Snowflake | `snowflake` | [snowflake](snowflake.md) |
| Amazon Redshift | `redshift` | [redshift](redshift.md) |
| Databricks SQL warehouse and Unity Catalog | `databricks` | [databricks](databricks.md) |
| Google BigQuery | `bigquery` | [bigquery](bigquery.md) |
| MongoDB, Atlas, DocumentDB, Cosmos DB for MongoDB | `mongodb` | [mongodb](mongodb.md) |
| Amazon DynamoDB | `dynamodb` | [dynamodb](dynamodb.md) |
| Apache Cassandra, ScyllaDB, Amazon Keyspaces | `cassandra` | [cassandra](cassandra.md) |
| Elasticsearch and OpenSearch | `-` | [search](search.md) |
| Redis, Valkey, ElastiCache | `redis` | [redis](redis.md) |
| Azure Cosmos DB (NoSQL API) | `cosmos` | [cosmos](cosmos.md) |
| Google Firestore | `firestore` | [firestore](firestore.md) |
| Amazon S3 and S3-compatible stores (R2, MinIO, Wasabi, Oracle Cloud) | `s3` | [s3](s3.md) |
| Azure Blob Storage and ADLS Gen2 | `azure` | [azure](azure.md) |
| Google Cloud Storage | `gcs` | [gcs](gcs.md) |
| Delta Lake and Spark tables (Hive, Unity, Glue catalogs) | `delta / spark` | [lakehouse](lakehouse.md) |

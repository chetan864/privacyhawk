"""Built-in readers. Each one is a plug-in with the shape of model.Reader; the core never imports them by name.
A new reader is a class with name, priority, can_open() and open(), registered from a pip package's
"privacyhawk.plugins" entry point or with registry.add_reader(). Every reader is read-only."""
from .bigquery_reader import BigQueryReader
from .csv_reader import CsvReader
from .excel_reader import ExcelReader
from .folder_reader import FolderReader
from .json_reader import JsonReader
from .lakehouse_readers import DeltaReader, SparkReader
from .nosql_readers import (CassandraReader, CosmosReader, DynamoReader, FirestoreReader, MongoReader, RedisReader,
                            SearchReader)
from .objectstore_readers import AzureBlobReader, GcsReader, S3Reader
from .parquet_reader import ParquetReader
from .postgres_reader import PostgresReader, safe_dsn
from .sql_readers import (DatabricksReader, MySqlReader, OracleReader, RedshiftReader, SnowflakeReader,
                          SqlServerReader)
from .sqlite_reader import SqliteReader

BUILTIN_READERS = [
    # databases and warehouses
    PostgresReader(), MySqlReader(), SqlServerReader(), OracleReader(), SnowflakeReader(), RedshiftReader(),
    DatabricksReader(), BigQueryReader(), SqliteReader(),
    # NoSQL
    MongoReader(), DynamoReader(), CassandraReader(), SearchReader(), RedisReader(), CosmosReader(),
    FirestoreReader(),
    # cloud storage and lakehouse
    S3Reader(), AzureBlobReader(), GcsReader(), DeltaReader(), SparkReader(),
    # local files
    FolderReader(), CsvReader(), JsonReader(), ExcelReader(), ParquetReader(),
]

__all__ = ["BUILTIN_READERS", "safe_dsn"]

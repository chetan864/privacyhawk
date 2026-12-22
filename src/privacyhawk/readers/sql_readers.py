"""SQL warehouse and database readers. All read-only; credentials come from the URL or environment
variables and never reach a report (tables are labelled with model.safe_target).

  mysql://user:pass@host:3306/db            MySQL, MariaDB, Amazon RDS/Aurora MySQL, Azure Database for MySQL,
                                             Google Cloud SQL for MySQL, TiDB          (pip install privacyhawk[mysql])
  sqlserver://user:pass@host:1433/db         SQL Server, Azure SQL Database / Managed Instance, Amazon RDS for
                                             SQL Server                                 (privacyhawk[sqlserver])
  synapse://host/db, fabric://host/db        Azure Synapse SQL, Microsoft Fabric warehouse, through ODBC Driver 18
                                             with Microsoft Entra sign-in               (privacyhawk[fabric])
  oracle://user:pass@host:1521/service       Oracle Database, Amazon RDS for Oracle, Oracle Autonomous Database
                                             (add ?config_dir=/path/to/wallet)          (privacyhawk[oracle])
  snowflake://user@account/db?warehouse=WH   Snowflake; password in SNOWFLAKE_PASSWORD  (privacyhawk[snowflake])
  redshift://user:pass@host:5439/db          Amazon Redshift (Postgres protocol)        (privacyhawk[redshift])
  databricks://host/sql/1.0/warehouses/ID?catalog=main
                                             Databricks SQL warehouse / Unity Catalog; token in DATABRICKS_TOKEN
                                                                                        (privacyhawk[databricks])
Postgres-compatible managed databases (Amazon RDS/Aurora PostgreSQL, Azure Database for PostgreSQL, Google
Cloud SQL and AlloyDB, Supabase, Neon) use postgresql:// and the Postgres reader.
"""
import os

from ._sql import SqlReader
from ._util import Url


def _need(module, extra):
    try:
        return __import__(module, fromlist=["_"])
    except ImportError as e:
        raise RuntimeError(f"this reader needs {module}: pip install privacyhawk[{extra}]") from e


class MySqlReader(SqlReader):
    name = "mysql"
    schemes = ("mysql", "mariadb")
    quote = ("`", "`")
    system_schemas = SqlReader.system_schemas | {"sys"}

    random_fn = "RAND()"
    def connect(self, url: Url, target: str):
        pymysql = _need("pymysql", "mysql")
        return pymysql.connect(host=url.host or "localhost", port=url.port or 3306, user=url.user,
                               password=url.password if url.password is not None else os.environ.get("MYSQL_PASSWORD"),
                               database=url.path or None, read_timeout=300, charset="utf8mb4",
                               ssl={"ca": url.params["ssl_ca"]} if "ssl_ca" in url.params else None)

    def make_read_only(self, conn):
        with conn.cursor() as cur:
            cur.execute("SET SESSION TRANSACTION READ ONLY")

    def list_tables(self, conn, url):
        found = super().list_tables(conn, url)
        return [(s, t) for s, t in found if not url.path or str(s) == url.path]


class SqlServerReader(SqlReader):
    name = "sqlserver"
    schemes = ("sqlserver", "mssql", "azuresql", "synapse", "fabric")
    quote = ("[", "]")
    limit_style = "top"
    system_schemas = SqlReader.system_schemas | {"guest", "db_owner", "db_accessadmin"}

    random_fn = "NEWID()"
    def connect(self, url: Url, target: str):
        if url.scheme in ("synapse", "fabric") or url.params.get("odbc"):
            pyodbc = _need("pyodbc", "fabric")
            auth = url.param("authentication", "ActiveDirectoryDefault")
            parts = [f"Driver={{{url.param('driver', 'ODBC Driver 18 for SQL Server')}}}",
                     f"Server=tcp:{url.host},{url.port or 1433}", f"Database={url.path}",
                     "Encrypt=yes", "ApplicationIntent=ReadOnly"]
            if url.user:
                parts += [f"Uid={url.user}", f"Pwd={url.password or os.environ.get('MSSQL_PASSWORD', '')}"]
            else:
                parts.append(f"Authentication={auth}")
            return pyodbc.connect(";".join(parts), readonly=True)
        pymssql = _need("pymssql", "sqlserver")
        return pymssql.connect(server=url.host or "localhost", port=str(url.port or 1433), user=url.user,
                               password=url.password if url.password is not None else os.environ.get("MSSQL_PASSWORD"),
                               database=url.path or "master", tds_version=url.param("tds_version", "7.4"),
                               login_timeout=30)

    def make_read_only(self, conn):
        cur = conn.cursor()
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        cur.close()


class OracleReader(SqlReader):
    name = "oracle"
    schemes = ("oracle",)
    limit_style = "fetch"
    tables_sql = ("SELECT owner, table_name FROM all_tables UNION ALL SELECT owner, view_name FROM all_views "
                  "ORDER BY 1, 2")
    system_schemas = {s.lower() for s in (
        "SYS", "SYSTEM", "OUTLN", "XDB", "MDSYS", "CTXSYS", "ORDSYS", "ORDDATA", "WMSYS", "LBACSYS", "DVSYS",
        "OLAPSYS", "GSMADMIN_INTERNAL", "APPQOSSYS", "DBSNMP", "AUDSYS", "OJVMSYS", "DVF", "GGSYS", "DBSFWUSER",
        "REMOTE_SCHEDULER_AGENT", "ORDPLUGINS", "SI_INFORMTN_SCHEMA", "C##CLOUD$SERVICE", "C##ADP$SERVICE",
        "C##OMLMON", "C##API", "C##CLOUD_OPS", "C##DV_ACCT_ADMIN", "C##DV_OWNER", "ADBSNMP", "GSMCATUSER",
        "GSMUSER", "PDBADMIN", "MDDATA", "DIP", "XS$NULL", "ANONYMOUS", "SYSBACKUP", "SYSDG", "SYSKM", "SYSRAC",
        "OML$PROXY", "OMLMON", "ADMIN_NOTUSED", "OPS$ORACLE", "SYS$UMF", "VECSYS", "GSMROOTUSER", "DGPDB_INT")}

    random_fn = "DBMS_RANDOM.VALUE"
    def connect(self, url: Url, target: str):
        oracledb = _need("oracledb", "oracle")
        password = url.password if url.password is not None else os.environ.get("ORACLE_PASSWORD")
        cfg = url.param("config_dir")  # Autonomous Database wallet folder
        if cfg:
            return oracledb.connect(user=url.user, password=password, dsn=url.host, config_dir=cfg,
                                    wallet_location=url.param("wallet_location", cfg),
                                    wallet_password=os.environ.get("ORACLE_WALLET_PASSWORD"))
        return oracledb.connect(user=url.user, password=password,
                                dsn=f"{url.host}:{url.port or 1521}/{url.path}")

    # No "SET TRANSACTION READ ONLY" here: Oracle then refuses tables changed after the transaction began
    # (ORA-01466). PrivacyHawk only ever sends SELECT; use a read-only database user as well.

    def list_tables(self, conn, url):
        found = super().list_tables(conn, url)
        return [(s, t) for s, t in found if not str(s).startswith("APEX_") and "$" not in str(t)]


class SnowflakeReader(SqlReader):
    name = "snowflake"
    schemes = ("snowflake",)
    system_schemas = {"information_schema"}

    def sample_select(self, schema, table, n):
        return f"SELECT * FROM {self.relation(schema, table)} SAMPLE ({int(n)} ROWS)"

    def connect(self, url: Url, target: str):
        sf = _need("snowflake.connector", "snowflake")
        db, _, schema = url.path.partition("/")
        if not db:
            raise ValueError("Snowflake targets need a database: snowflake://user@account/DATABASE?warehouse=WH")
        kw = dict(user=url.user or os.environ.get("SNOWFLAKE_USER"), account=url.host,
                  password=url.password or os.environ.get("SNOWFLAKE_PASSWORD"),
                  database=db or None, schema=schema or None, warehouse=url.param("warehouse"),
                  role=url.param("role"), session_parameters={"QUERY_TAG": "privacyhawk read-only scan"})
        if url.param("authenticator"):
            kw["authenticator"] = url.param("authenticator")
        if os.environ.get("SNOWFLAKE_PRIVATE_KEY_FILE"):
            kw["private_key_file"] = os.environ["SNOWFLAKE_PRIVATE_KEY_FILE"]
            kw.pop("password")
        return sf.connect(**{k: v for k, v in kw.items() if v is not None})

    def make_read_only(self, conn):
        pass  # Snowflake has no read-only session switch; use a role that only has SELECT


class RedshiftReader(SqlReader):
    name = "redshift"
    schemes = ("redshift",)
    system_schemas = SqlReader.system_schemas | {"pg_internal", "pg_auto_copy"}

    def connect(self, url: Url, target: str):
        psycopg = _need("psycopg", "redshift")
        return psycopg.connect(host=url.host, port=url.port or 5439, dbname=url.path or "dev", user=url.user,
                               password=url.password if url.password is not None else os.environ.get("REDSHIFT_PASSWORD"),
                               sslmode=url.param("sslmode", "require"))

    def make_read_only(self, conn):
        conn.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")


class DatabricksReader(SqlReader):
    name = "databricks"
    schemes = ("databricks",)
    quote = ("`", "`")
    tables_sql = ("SELECT table_schema, table_name FROM information_schema.tables "
                  "WHERE table_schema <> 'information_schema' ORDER BY 1, 2")

    random_fn = "RAND()"
    def connect(self, url: Url, target: str):
        dbsql = _need("databricks.sql", "databricks")
        if not url.path:
            raise ValueError("Databricks targets need the warehouse path: databricks://HOST/sql/1.0/warehouses/ID")
        return dbsql.connect(server_hostname=url.host, http_path="/" + url.path,
                             access_token=url.password or os.environ.get("DATABRICKS_TOKEN"),
                             catalog=url.param("catalog"), schema=url.param("schema"))


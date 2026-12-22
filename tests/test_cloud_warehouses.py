"""Snowflake, BigQuery, Databricks, Synapse/Fabric and Firestore, tested without a cloud account.

  Snowflake   fakesnow (Snowflake's connector API on DuckDB)                    runs when fakesnow is installed
  BigQuery    the real google-cloud-bigquery client against a local server that
              answers BigQuery's documented REST shapes (recorded responses)     runs when the client is installed
  Databricks  databricks-sql-connector's connect() replaced by a recording fake  runs when the connector is installed
  Fabric      pyodbc replaced by a fake that records the ODBC string and sends
              the reader's T-SQL to a real SQL Server (PH_TEST_MSSQL)           string test always; SQL with PH_TEST_MSSQL
  Firestore   the Firestore emulator (FIRESTORE_EMULATOR_HOST)                   runs when the emulator is set
"""
import datetime as dt
import json
import os
import sqlite3
import sys
import threading
import types
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest

from privacyhawk import config, registry, scanner
from privacyhawk.readers._util import Url
from privacyhawk.writers import to_dict

from test_stand_ins import COLS, PEOPLE, _doc, check

AS_OF = dt.date(2026, 12, 22)


def scan(target):
    reg = registry.build()
    tables = reg.open(target)
    return tables, scanner.scan(tables, config.Settings(region="local"), reg, AS_OF)


# ---------------- Snowflake ----------------

def test_snowflake_with_fakesnow(monkeypatch):
    fakesnow = pytest.importorskip("fakesnow")
    import snowflake.connector
    monkeypatch.setenv("SNOWFLAKE_PASSWORD", "sf-secret-pw")
    with fakesnow.patch():
        conn = snowflake.connector.connect(database="CRM", schema="PUBLIC")
        cur = conn.cursor()
        cur.execute("CREATE TABLE customers (id INT, full_name TEXT, mobile TEXT, pan TEXT, aadhaar TEXT, "
                    "email TEXT, last_login TEXT)")
        cur.executemany("INSERT INTO customers VALUES (%s, %s, %s, %s, %s, %s, %s)",
                        [tuple(str(p[c]) for c in COLS) for p in PEOPLE])
        conn.commit()
        target = "snowflake://scanner@myorg-acct/CRM/PUBLIC?warehouse=SCAN_WH&role=READER"
        tables, r = scan(target)
    names = [t.name.upper() for t in tables]
    assert "PUBLIC.CUSTOMERS" in names
    check(r, target, "CUSTOMERS")
    assert "sf-secret-pw" not in json.dumps(to_dict(r))


def test_snowflake_needs_a_database():
    pytest.importorskip("snowflake.connector")
    with pytest.raises(ValueError, match="database"):
        registry.build().readers["snowflake"].connect(Url("snowflake://u@acct"), "snowflake://u@acct")


# ---------------- BigQuery ----------------

def _bq_value(field, value):
    if field.get("type") == "RECORD":
        return {"f": [{"v": _bq_value(sub, value[sub["name"]])} for sub in field["fields"]]}
    return None if value is None else str(value)


BQ_SCHEMA = {"fields": [
    {"name": "id", "type": "INTEGER"}, {"name": "name", "type": "STRING"},
    {"name": "kyc", "type": "RECORD", "fields": [{"name": "pan", "type": "STRING"}, {"name": "aadhaar", "type": "STRING"}]},
    {"name": "contact", "type": "RECORD", "fields": [{"name": "mobile", "type": "STRING"}, {"name": "email", "type": "STRING"}]},
]}


class FakeBigQuery(BaseHTTPRequestHandler):
    """Answers the four BigQuery REST calls a table read uses, in the documented response shapes."""
    calls: list = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urlsplit(self.path)
        self.calls.append(u.path)
        parts = u.path.strip("/").split("/")  # bigquery v2 projects P datasets D tables T data
        p = parts[3]
        if parts[4:] == ["datasets"]:
            body = {"kind": "bigquery#datasetList",
                    "datasets": [{"datasetReference": {"projectId": p, "datasetId": "crm"}, "id": f"{p}:crm"}]}
        elif len(parts) == 7 and parts[6] == "tables":
            body = {"kind": "bigquery#tableList", "totalItems": 2, "tables": [
                {"tableReference": {"projectId": p, "datasetId": "crm", "tableId": "customers"}, "type": "TABLE"},
                {"tableReference": {"projectId": p, "datasetId": "crm", "tableId": "customers_v"}, "type": "VIEW"}]}
        elif len(parts) == 8:
            body = {"kind": "bigquery#table", "type": "TABLE", "schema": BQ_SCHEMA, "numRows": str(len(PEOPLE)),
                    "tableReference": {"projectId": p, "datasetId": "crm", "tableId": parts[7]}}
        elif len(parts) == 9 and parts[8] == "data":
            n = int(parse_qs(u.query).get("maxResults", [len(PEOPLE)])[0])
            rows = []
            for i, person in enumerate(PEOPLE[:n]):
                d = {"id": i + 1, "name": person["full_name"], **_doc(person)}
                rows.append({"f": [{"v": _bq_value(f, d[f["name"]])} for f in BQ_SCHEMA["fields"]]})
            body = {"kind": "bigquery#tableDataList", "totalRows": str(len(PEOPLE)), "rows": rows}
        else:
            self.send_response(404)
            self.end_headers()
            return
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):  # jobs.insert / jobs.query would bill; the reader must never call them
        self.calls.append("POST " + self.path)
        self.send_response(500)
        self.end_headers()


def test_bigquery_reads_tables_without_queries():
    pytest.importorskip("google.cloud.bigquery")
    FakeBigQuery.calls = []
    srv = HTTPServer(("127.0.0.1", 0), FakeBigQuery)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        target = f"bigquery://ph-proj/crm?endpoint=http://127.0.0.1:{srv.server_port}"
        tables, r = scan(target)
    finally:
        srv.shutdown()
    by_name = {t.name: t for t in tables}
    assert by_name["crm.customers_v"].error.startswith("skipped")  # a view is not queried
    assert {"kyc.pan", "kyc.aadhaar", "contact.email"} <= {f.column for f in r.findings}
    check(r, target)
    assert not [c for c in FakeBigQuery.calls if c.startswith("POST") or "/queries" in c or "/jobs" in c]


# ---------------- Databricks ----------------

def _sqlite_people(path):
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE customers (" + ", ".join(f"{c} TEXT" for c in COLS) + ")")
    con.executemany(f"INSERT INTO customers VALUES ({', '.join('?' * len(COLS))})",
                    [tuple(str(p[c]) for c in COLS) for p in PEOPLE])
    con.commit()
    con.close()


class _RecordingConn:
    """A DB-API connection standing in for a Databricks SQL warehouse: answers information_schema and runs the
    reader's other SQL (backtick-quoted, LIMIT) on SQLite, which accepts the same syntax."""

    def __init__(self, path, log):
        self.db, self.log = sqlite3.connect(path), log

    def cursor(self):
        conn = self

        class Cur:
            description = None

            def execute(self, sql, *a):
                conn.log.append(sql)
                if "information_schema.tables" in sql:
                    self._rows, self.description = [("default", "customers")], [("table_schema",), ("table_name",)]
                    return
                c = conn.db.execute(sql.replace("`default`.", ""))
                self.description = c.description
                self._rows = c.fetchall()

            def fetchall(self):
                rows, self._rows = self._rows, []
                return rows

            def fetchmany(self, n):
                rows, self._rows = self._rows[:n], self._rows[n:]
                return rows

            def close(self):
                pass

        return Cur()

    def close(self):
        self.db.close()


def test_databricks_contract(tmp_path, monkeypatch):
    dbsql = pytest.importorskip("databricks.sql")
    path = tmp_path / "wh.db"
    _sqlite_people(path)
    log, seen = [], {}

    def fake_connect(**kw):
        seen.update(kw)
        return _RecordingConn(path, log)

    monkeypatch.setattr(dbsql, "connect", fake_connect)
    monkeypatch.setenv("DATABRICKS_TOKEN", "dapi-secret-token")
    target = "databricks://adb-123.azuredatabricks.net/sql/1.0/warehouses/abc123?catalog=main"
    tables, r = scan(target)
    assert seen["server_hostname"] == "adb-123.azuredatabricks.net"
    assert seen["http_path"] == "/sql/1.0/warehouses/abc123"
    assert seen["access_token"] == "dapi-secret-token" and seen["catalog"] == "main"
    assert any("SELECT * FROM `default`.`customers` LIMIT" in s for s in log)
    assert all(s.lstrip().upper().startswith("SELECT") for s in log)  # nothing but reads
    check(r, target)
    assert "dapi-secret-token" not in json.dumps(to_dict(r))


# ---------------- Synapse / Fabric ----------------

def _fake_pyodbc(log, real=None):
    mod = types.ModuleType("pyodbc")

    def connect(connstr, readonly=False):
        log.append((connstr, readonly))
        if real is None:
            raise RuntimeError("no server in this test")
        return real()

    mod.connect = connect
    return mod


def test_fabric_odbc_string(monkeypatch):
    log = []
    monkeypatch.setitem(sys.modules, "pyodbc", _fake_pyodbc(log))
    reader = registry.build().readers["sqlserver"]
    with pytest.raises(RuntimeError):
        reader.connect(Url("fabric://abc.datawarehouse.fabric.microsoft.com/SalesWH"), "")
    s, ro = log[-1]
    assert ro is True
    for part in ("Driver={ODBC Driver 18 for SQL Server}", "Server=tcp:abc.datawarehouse.fabric.microsoft.com,1433",
                 "Database=SalesWH", "Encrypt=yes", "ApplicationIntent=ReadOnly", "Authentication=ActiveDirectoryDefault"):
        assert part in s
    with pytest.raises(RuntimeError):
        reader.connect(Url("synapse://ws.sql.azuresynapse.net/dw?authentication=ActiveDirectoryServicePrincipal"), "")
    assert "Authentication=ActiveDirectoryServicePrincipal" in log[-1][0]


def test_fabric_tsql_on_real_sql_server(monkeypatch):
    t = os.environ.get("PH_TEST_MSSQL")
    if not t:
        pytest.skip("set PH_TEST_MSSQL to run the Fabric/Synapse T-SQL against SQL Server")
    import pymssql
    u = Url(t)

    def real():
        return pymssql.connect(server=u.host, port=str(u.port), user=u.user, password=u.password, database="phfabric")

    admin = pymssql.connect(server=u.host, port=str(u.port), user=u.user, password=u.password, autocommit=True)
    cur = admin.cursor()
    cur.execute("IF DB_ID('phfabric') IS NULL CREATE DATABASE phfabric")
    admin.close()
    c = real()
    cur = c.cursor()
    cur.execute("IF OBJECT_ID('dbo.customers') IS NOT NULL DROP TABLE dbo.customers")
    cur.execute("CREATE TABLE dbo.customers (" + ", ".join(f"{k} nvarchar(80)" for k in COLS) + ")")
    cur.executemany(f"INSERT INTO dbo.customers VALUES ({', '.join(['%s'] * len(COLS))})",
                    [tuple(str(p[k]) for k in COLS) for p in PEOPLE])
    c.commit()
    c.close()
    log = []
    monkeypatch.setitem(sys.modules, "pyodbc", _fake_pyodbc(log, real))
    target = "fabric://abc.datawarehouse.fabric.microsoft.com/phfabric"
    _, r = scan(target)
    assert log and all(ro for _, ro in log)
    check(r, target)


# ---------------- Firestore ----------------

def test_firestore_emulator():
    if not os.environ.get("FIRESTORE_EMULATOR_HOST"):
        pytest.skip("set FIRESTORE_EMULATOR_HOST to run against the Firestore emulator")
    from google.cloud import firestore
    db = firestore.Client(project="ph-test")
    for d in db.collection("customers").stream():
        d.reference.delete()
    for p in PEOPLE:
        db.collection("customers").document(str(p["id"])).set(_doc(p))
    db.collection("audit").document("x").set({"note": "nothing personal"})
    tables, r = scan("firestore://ph-test?collections=customers")
    assert [t.name for t in tables] == ["customers"]
    assert {"kyc.pan", "contact.email"} <= {f.column for f in r.findings}
    check(r, "firestore://ph-test")

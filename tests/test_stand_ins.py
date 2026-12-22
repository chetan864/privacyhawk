"""Readers against real local stand-ins (Docker containers, emulators). Each test runs only when its
PH_TEST_* variable points to a running service, so a plain `pytest` stays offline. Every service is seeded
with the same made-up customers, scanned, and checked for (a) the identifiers found and (b) no password or
raw identifier in the report."""
import datetime as dt
import io
import json
import os
import random

import pytest

from privacyhawk import config, demo, registry, scanner
from privacyhawk.readers._util import Url
from privacyhawk.writers import to_dict

AS_OF = dt.date(2026, 12, 22)
EXPECT = {"pan", "aadhaar", "phone_in", "email"}


def people(n=30):
    r = random.Random(11)
    out = []
    for i in range(n):
        name = demo.name(r)
        out.append({"id": i + 1, "full_name": name, "mobile": demo.mobile(r), "pan": demo.pan(r),
                    "aadhaar": demo.aadhaar(r), "email": f"user{i}@example.in",
                    "last_login": (AS_OF - dt.timedelta(days=r.randint(0, 2000))).isoformat()})
    return out


PEOPLE = people()
COLS = list(PEOPLE[0])


def scan(target, region="local"):
    reg = registry.build()
    tables = reg.open(target)
    assert tables, "reader returned no tables"
    s = config.Settings(region=region)
    return tables, scanner.scan(tables, s, reg, AS_OF)


def check(result, target, table_hint="customers"):
    kinds = {f.kind for f in result.findings if table_hint in f.table and f.evidence == "values"}
    assert EXPECT <= kinds, f"found {sorted(kinds)}"
    text = json.dumps(to_dict(result))
    url = Url(target)
    if url.password:
        assert url.password not in text
    for p in PEOPLE:
        assert p["pan"] not in text and p["aadhaar"] not in text and p["email"] not in text


def env(name):
    v = os.environ.get(name)
    if not v:
        pytest.skip(f"set {name} to run this stand-in test")
    return v


# ---------------- SQL ----------------

def _sql_seed(conn, ddl, insert, placeholder):
    cur = conn.cursor()
    for stmt in ddl:
        try:
            cur.execute(stmt)
        except Exception:
            conn.rollback() if hasattr(conn, "rollback") else None
    ph = ", ".join([placeholder] * len(COLS))
    cur.executemany(insert.format(cols=", ".join(COLS), ph=ph), [tuple(p[c] for c in COLS) for p in PEOPLE])
    conn.commit()
    cur.close()


def test_postgres_and_redshift_protocol():
    t = env("PH_TEST_PG")
    import psycopg
    with psycopg.connect(t) as c:
        c.execute("DROP SCHEMA IF EXISTS ph CASCADE")
        c.execute("CREATE SCHEMA ph")
        c.execute("CREATE TABLE ph.customers (id int, full_name text, mobile text, pan text, aadhaar text, "
                  "email text, last_login date)")
        with c.cursor() as cur:
            cur.executemany("INSERT INTO ph.customers VALUES (%s,%s,%s,%s,%s,%s,%s)",
                            [tuple(p[k] for k in COLS) for p in PEOPLE])
    _, r = scan(t)
    check(r, t)
    # The Redshift reader speaks the Postgres protocol; a local Postgres stands in for Redshift.
    rs = t.replace("postgresql://", "redshift://", 1) + "?sslmode=disable"
    _, r = scan(rs)
    check(r, rs)


def test_mysql():
    t = env("PH_TEST_MYSQL")
    import pymysql
    u = Url(t)
    conn = pymysql.connect(host=u.host, port=u.port, user=u.user, password=u.password, database=u.path)
    _sql_seed(conn, ["DROP TABLE IF EXISTS customers",
                     "CREATE TABLE customers (id int, full_name varchar(80), mobile varchar(20), pan varchar(10), "
                     "aadhaar varchar(14), email varchar(80), last_login date)"],
              "INSERT INTO customers ({cols}) VALUES ({ph})", "%s")
    conn.close()
    _, r = scan(t)
    check(r, t)
    # the reader really is read-only
    import pymysql as pm
    reader = registry.build().readers["mysql"]
    c = reader.connect(Url(t), t)
    reader.make_read_only(c)
    with pytest.raises(pm.err.MySQLError):
        with c.cursor() as cur:
            cur.execute("INSERT INTO customers (id) VALUES (999)")
    c.close()


def test_sqlserver():
    t = env("PH_TEST_MSSQL")
    import pymssql
    u = Url(t)
    conn = pymssql.connect(server=u.host, port=str(u.port), user=u.user, password=u.password, database=u.path)
    _sql_seed(conn, ["IF OBJECT_ID('dbo.customers') IS NOT NULL DROP TABLE dbo.customers",
                     "CREATE TABLE dbo.customers (id int, full_name nvarchar(80), mobile nvarchar(20), "
                     "pan nvarchar(10), aadhaar nvarchar(14), email nvarchar(80), last_login date)"],
              "INSERT INTO dbo.customers ({cols}) VALUES ({ph})", "%s")
    conn.close()
    _, r = scan(t)
    check(r, t)


def test_oracle():
    t = env("PH_TEST_ORACLE")
    import oracledb
    u = Url(t)
    conn = oracledb.connect(user=u.user, password=u.password, dsn=f"{u.host}:{u.port}/{u.path}")
    cur = conn.cursor()
    try:
        cur.execute("DROP TABLE customers")
    except oracledb.Error:
        pass
    cur.execute("CREATE TABLE customers (id NUMBER, full_name VARCHAR2(80), mobile VARCHAR2(20), pan VARCHAR2(10), "
                "aadhaar VARCHAR2(14), email VARCHAR2(80), last_login VARCHAR2(10))")
    cur.executemany("INSERT INTO customers VALUES (:1,:2,:3,:4,:5,:6,:7)", [tuple(p[k] for k in COLS) for p in PEOPLE])
    conn.commit()
    conn.close()
    _, r = scan(t)
    check(r, t, "CUSTOMERS")


# ---------------- NoSQL ----------------

def _doc(p):
    return {"name": p["full_name"], "kyc": {"pan": p["pan"], "aadhaar": p["aadhaar"]},
            "contact": {"mobile": p["mobile"], "email": p["email"]}, "last_login": p["last_login"]}


def test_mongodb_nested():
    t = env("PH_TEST_MONGO")
    import pymongo
    db = pymongo.MongoClient(t)[Url(t).path]
    db.customers.drop()
    db.customers.insert_many([_doc(p) for p in PEOPLE])
    _, r = scan(t)
    check(r, t)
    cols = {f.column for f in r.findings}
    assert {"kyc.pan", "kyc.aadhaar", "contact.email"} <= cols


def test_cassandra():
    t = env("PH_TEST_CASSANDRA")
    from cassandra.cluster import Cluster
    u = Url(t)
    s = Cluster([u.host], port=u.port).connect()
    s.execute(f"CREATE KEYSPACE IF NOT EXISTS {u.path} WITH replication = {{'class':'SimpleStrategy','replication_factor':1}}")
    s.execute(f"DROP TABLE IF EXISTS {u.path}.customers")
    s.execute(f"CREATE TABLE {u.path}.customers (id int PRIMARY KEY, full_name text, mobile text, pan text, "
              "aadhaar text, email text, last_login text)")
    ins = s.prepare(f"INSERT INTO {u.path}.customers (id, full_name, mobile, pan, aadhaar, email, last_login) "
                    "VALUES (?,?,?,?,?,?,?)")
    for p in PEOPLE:
        s.execute(ins, tuple(p[k] for k in COLS))
    _, r = scan(t)
    check(r, t)


def test_opensearch():
    t = env("PH_TEST_OPENSEARCH")
    from opensearchpy import OpenSearch, helpers
    u = Url(t)
    c = OpenSearch(hosts=[f"http://{u.host}:{u.port}"])
    if c.indices.exists(index="customers"):
        c.indices.delete(index="customers")
    helpers.bulk(c, [{"_index": "customers", "_source": _doc(p)} for p in PEOPLE], refresh=True)
    _, r = scan(t)
    check(r, t)


def test_redis():
    t = env("PH_TEST_REDIS")
    import redis
    c = redis.Redis.from_url(t, decode_responses=True)
    c.flushdb()
    for p in PEOPLE[:15]:
        c.hset(f"customer:{p['id']}", mapping={k: str(v) for k, v in p.items()})
    for p in PEOPLE[15:]:
        c.set(f"customer:{p['id']}", json.dumps(p))
    _, r = scan(t)
    check(r, t, "customer")


def test_dynamodb_local():
    t = env("PH_TEST_DYNAMO")
    import boto3
    u = Url(t)
    res = boto3.resource("dynamodb", region_name=u.host, endpoint_url=u.param("endpoint"))
    try:
        res.Table("customers").delete()
    except Exception:
        pass
    tb = res.create_table(TableName="customers", KeySchema=[{"AttributeName": "id", "KeyType": "HASH"}],
                          AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "N"}],
                          BillingMode="PAY_PER_REQUEST")
    for p in PEOPLE:
        tb.put_item(Item={**_doc(p), "id": p["id"]})
    _, r = scan(t)
    check(r, t)


# ---------------- cloud storage and lakehouse ----------------

def _csv_bytes():
    buf = io.StringIO()
    import csv
    w = csv.writer(buf)
    w.writerow(COLS)
    for p in PEOPLE:
        w.writerow([p[c] for c in COLS])
    return buf.getvalue().encode()


def _jsonl_bytes():
    return "".join(json.dumps(_doc(p)) + "\n" for p in PEOPLE).encode()


def test_s3_compatible_endpoint():
    t = env("PH_TEST_S3")
    import boto3
    u = Url(t)
    c = boto3.client("s3", endpoint_url=u.param("endpoint"), region_name=u.param("region"))
    try:
        c.create_bucket(Bucket=u.host, CreateBucketConfiguration={"LocationConstraint": u.param("region")})
    except c.exceptions.BucketAlreadyOwnedByYou:
        pass
    c.put_object(Bucket=u.host, Key=f"{u.path}/customers.csv", Body=_csv_bytes())
    c.put_object(Bucket=u.host, Key=f"{u.path}/customers_events.jsonl", Body=_jsonl_bytes())
    c.put_object(Bucket=u.host, Key=f"{u.path}/readme.txt", Body=b"not data")
    tables, r = scan(t)
    assert {x.source for x in tables} == {f"s3://{u.host}/{u.path}/customers.csv",
                                          f"s3://{u.host}/{u.path}/customers_events.jsonl"}
    check(r, t)


def test_azure_blob_azurite():
    t = env("PH_TEST_AZURE")
    from azure.storage.blob import BlobServiceClient
    svc = BlobServiceClient.from_connection_string(os.environ["AZURE_STORAGE_CONNECTION_STRING"])
    u = Url(t)
    container, _, prefix = u.path.partition("/")
    cc = svc.get_container_client(container)
    if not cc.exists():
        cc.create_container()
    cc.upload_blob(f"{prefix}/customers.csv", _csv_bytes(), overwrite=True)
    tables, r = scan(t)
    assert tables[0].source.startswith("az://")
    check(r, t)


def test_delta_local(tmp_path):
    deltalake = pytest.importorskip("deltalake")
    pa = pytest.importorskip("pyarrow")
    path = tmp_path / "customers_delta"
    old = pa.table({c: [str(p[c]) for p in PEOPLE[:5]] for c in COLS})
    deltalake.write_deltalake(str(path), old)
    deltalake.write_deltalake(str(path), pa.table({c: [str(p[c]) for p in PEOPLE] for c in COLS}), mode="overwrite")
    tables, r = scan(str(path))
    assert len(tables) == 1  # one Delta table, not one per Parquet file
    assert sum(1 for _ in tables[0].rows(None)) == len(PEOPLE)  # current version only
    check(r, str(path), "customers_delta")


def test_elasticsearch():
    t = env("PH_TEST_ES")
    import urllib.request
    u = Url(t)
    base = f"http://{u.host}:{u.port}"
    try:
        urllib.request.urlopen(urllib.request.Request(f"{base}/customers", method="DELETE"))
    except Exception:
        pass
    lines = "".join(json.dumps({"index": {"_index": "customers"}}) + "\n" + json.dumps(_doc(p)) + "\n"
                    for p in PEOPLE)
    urllib.request.urlopen(urllib.request.Request(f"{base}/_bulk?refresh=true", data=lines.encode(), method="POST",
                                                  headers={"Content-Type": "application/x-ndjson"}))
    _, r = scan(t)
    check(r, t)


def test_gcs_fake_server():
    t = env("PH_TEST_GCS")
    from google.auth.credentials import AnonymousCredentials
    from google.cloud import storage
    u = Url(t)
    c = storage.Client(credentials=AnonymousCredentials(), project="test",
                       client_options={"api_endpoint": u.param("endpoint")})
    try:
        b = c.create_bucket(u.host)
    except Exception:
        b = c.bucket(u.host)
    b.blob(f"{u.path}/customers.csv").upload_from_string(_csv_bytes())
    tables, r = scan(t)
    assert tables[0].source == f"gs://{u.host}/{u.path}/customers.csv"
    check(r, t)


def test_cosmos_emulator():
    t = env("PH_TEST_COSMOS")
    from azure.cosmos import CosmosClient, PartitionKey
    u = Url(t)
    c = CosmosClient(f"http://{u.host}:{u.port}/", credential=os.environ["COSMOS_KEY"])
    db = c.create_database_if_not_exists(u.path)
    try:
        db.delete_container("customers")
    except Exception:
        pass
    cont = db.create_container("customers", partition_key=PartitionKey(path="/id"))
    for p in PEOPLE:
        cont.upsert_item({"id": str(p["id"]), **_doc(p)})
    _, r = scan(t)
    check(r, t)


def test_spark_local(tmp_path):
    if not os.environ.get("PH_TEST_SPARK"):
        pytest.skip("set PH_TEST_SPARK=1 to run Spark locally")
    from pyspark.sql import SparkSession
    spark = (SparkSession.builder.master("local[1]").appName("ph-test")
             .config("spark.sql.warehouse.dir", str(tmp_path / "wh")).config("spark.ui.enabled", "false")
             .getOrCreate())
    spark.createDataFrame([tuple(str(p[c]) for c in COLS) for p in PEOPLE], COLS) \
        .write.mode("overwrite").saveAsTable("default.customers")
    tables, r = scan("spark:default.customers")
    assert [t.name for t in tables] == ["default.customers"]
    check(r, "spark:default.customers")

"""Document, key-value, wide-column and search stores. Read-only; nested documents become dotted columns.

  mongodb://user:pass@host:27017/db, mongodb+srv://...      MongoDB, Atlas, Amazon DocumentDB, Azure Cosmos DB
                                                             for MongoDB                    (privacyhawk[mongodb])
  dynamodb://ap-south-1/table  or  dynamodb://ap-south-1    Amazon DynamoDB (all tables); ?endpoint= for
                                                             DynamoDB Local; AWS credentials from the usual
                                                             chain                          (privacyhawk[dynamodb])
  cassandra://user:pass@host:9042/keyspace                  Apache Cassandra, ScyllaDB, DataStax Astra,
                                                             Amazon Keyspaces               (privacyhawk[cassandra])
  elasticsearch://host:9200/index-pattern                   Elasticsearch 7-9 / Elastic Cloud (?tls=1; key in
                                                             ELASTIC_API_KEY or user:pass in the URL)
  opensearch://host:9200/index-pattern                      OpenSearch / Amazon OpenSearch Service (basic auth)
                                                             (no extra install needed)
  redis://host:6379/0?match=user:*                          Redis, Valkey, Amazon ElastiCache, Azure Cache
                                                             (rediss:// for TLS)            (privacyhawk[redis])
  cosmos://account.documents.azure.com/database             Azure Cosmos DB (NoSQL API); key in COSMOS_KEY or
                                                             Microsoft Entra sign-in        (privacyhawk[cosmos])
  firestore://project/(default)                             Google Firestore; Google application default
                                                             credentials                    (privacyhawk[firestore])
"""
import json
import os

from ..model import safe_target
from ._util import Url, docs_to_table, scheme_of


def _need(module, extra):
    try:
        return __import__(module, fromlist=["_"])
    except ImportError as e:
        raise RuntimeError(f"this reader needs {module}: pip install privacyhawk[{extra}]") from e


class _Base:
    priority = 10
    schemes: tuple[str, ...] = ()

    def can_open(self, target: str) -> bool:
        return scheme_of(target) in self.schemes


class MongoReader(_Base):
    name = "mongodb"
    schemes = ("mongodb", "mongodb+srv")

    def open(self, target, open_any=None):
        pymongo = _need("pymongo", "mongodb")
        url = Url(target)
        client = pymongo.MongoClient(target, readPreference="secondaryPreferred", serverSelectionTimeoutMS=15000)
        label = safe_target(target)
        dbs = [url.path.split("/")[0]] if url.path else [d for d in client.list_database_names()
                                                          if d not in ("admin", "local", "config")]
        tables = []
        for dbname in dbs:
            for coll in sorted(client[dbname].list_collection_names()):
                if coll.startswith("system."):
                    continue

                def docs(limit, dbname=dbname, coll=coll):
                    cur = client[dbname][coll].find({}, limit=int(limit) if limit else 0, no_cursor_timeout=False)
                    for d in cur:
                        if "_id" in d and not isinstance(d["_id"], str):
                            d["_id"] = str(d["_id"])
                        yield d

                tables.append(docs_to_table(label, f"{dbname}.{coll}", docs))
        return tables


class DynamoReader(_Base):
    name = "dynamodb"
    schemes = ("dynamodb",)

    def open(self, target, open_any=None):
        boto3 = _need("boto3", "dynamodb")
        url = Url(target)
        region = url.host or os.environ.get("AWS_REGION", "ap-south-1")
        kw = {"region_name": region}
        if url.param("endpoint"):
            kw["endpoint_url"] = url.param("endpoint")
        res = boto3.resource("dynamodb", **kw)
        names = [url.path] if url.path else [t.name for t in res.tables.all()]
        label = f"dynamodb://{region}"
        tables = []
        for name in names:
            def docs(limit, name=name):
                t = res.Table(name)
                n, start = 0, None
                while True:
                    args = {"Limit": min(1000, limit - n) if limit else 1000}
                    if start:
                        args["ExclusiveStartKey"] = start
                    page = t.scan(**args)  # Scan only reads
                    for item in page.get("Items", []):
                        yield item
                        n += 1
                    start = page.get("LastEvaluatedKey")
                    if not start or (limit and n >= limit):
                        return
            tables.append(docs_to_table(label, name, docs))
        return tables


class CassandraReader(_Base):
    name = "cassandra"
    schemes = ("cassandra", "scylla")

    def open(self, target, open_any=None):
        cluster_mod = _need("cassandra.cluster", "cassandra")
        auth = _need("cassandra.auth", "cassandra")
        url = Url(target)
        provider = (auth.PlainTextAuthProvider(url.user, url.password or os.environ.get("CASSANDRA_PASSWORD", ""))
                    if url.user else None)
        cluster = cluster_mod.Cluster([url.host or "127.0.0.1"], port=url.port or 9042, auth_provider=provider)
        session = cluster.connect()
        ks_filter = url.path or None
        rows = session.execute("SELECT keyspace_name, table_name FROM system_schema.tables")
        names = sorted((r.keyspace_name, r.table_name) for r in rows
                       if not r.keyspace_name.startswith("system") and r.keyspace_name not in ("dse_system",)
                       and (ks_filter is None or r.keyspace_name == ks_filter))
        label = safe_target(target)
        tables = []
        for ks, tb in names:
            def docs(limit, ks=ks, tb=tb):
                q = f'SELECT * FROM "{ks}"."{tb}"' + (f" LIMIT {int(limit)}" if limit else "")
                for r in session.execute(q):
                    yield r._asdict()
            tables.append(docs_to_table(label, f"{ks}.{tb}", docs))
        return tables


class SearchReader(_Base):
    """Elasticsearch (7, 8, 9) and OpenSearch: each index is a table, documents are sampled with _search.
    Talks the plain REST API, so no client library or version match is needed. Read-only (GET and _search)."""
    name = "search"
    schemes = ("elasticsearch", "es", "opensearch")

    def _call(self, url: Url, path: str, body=None):
        import base64
        import ssl
        import urllib.request
        tls = url.param("tls") in ("1", "true", "yes")
        req = urllib.request.Request(f"{'https' if tls else 'http'}://{url.host}:{url.port or 9200}/{path}",
                                     data=json.dumps(body).encode() if body is not None else None,
                                     method="POST" if body is not None else "GET",
                                     headers={"Content-Type": "application/json", "Accept": "application/json"})
        if os.environ.get("ELASTIC_API_KEY"):
            req.add_header("Authorization", "ApiKey " + os.environ["ELASTIC_API_KEY"])
        elif url.user:
            pw = url.password or os.environ.get("SEARCH_PASSWORD", "")
            req.add_header("Authorization", "Basic " + base64.b64encode(f"{url.user}:{pw}".encode()).decode())
        ctx = ssl.create_default_context(cafile=url.param("ca")) if tls else None
        with urllib.request.urlopen(req, timeout=60, context=ctx) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def open(self, target, open_any=None):
        from urllib.parse import quote
        url = Url(target)
        pattern = url.path or "*"
        listed = self._call(url, f"_cat/indices/{quote(pattern, safe='*,-')}?format=json&h=index")
        names = sorted(i["index"] for i in listed if not i["index"].startswith("."))
        label = safe_target(target)
        tables = []
        for name in names:
            def docs(limit, name=name):
                size = min(int(limit) if limit else 10000, 10000)
                res = self._call(url, f"{quote(name)}/_search", {"size": size, "query": {"match_all": {}}})
                for hit in res["hits"]["hits"]:
                    yield hit.get("_source", {})
            tables.append(docs_to_table(label, name, docs))
        return tables


class RedisReader(_Base):
    """Keys are grouped into tables by the part before the first ':' (user:42 -> table user)."""
    name = "redis"
    schemes = ("redis", "rediss", "valkey")

    def open(self, target, open_any=None):
        redis = _need("redis", "redis")
        url = Url(target)
        t = target.replace("valkey://", "redis://", 1)
        client = redis.Redis.from_url(t.split("?")[0], decode_responses=True, socket_timeout=30)
        match = url.param("match", "*")
        max_keys = int(url.param("max_keys", "5000"))
        groups: dict[str, list[str]] = {}
        for i, key in enumerate(client.scan_iter(match=match, count=500)):
            if i >= max_keys:
                break
            groups.setdefault(key.split(":", 1)[0] if ":" in key else "(no prefix)", []).append(key)

        def value(key):
            kind = client.type(key)
            if kind == "string":
                v = client.get(key)
                try:
                    parsed = json.loads(v)
                    return parsed if isinstance(parsed, dict) else {"value": v}
                except (ValueError, TypeError):
                    return {"value": v}
            if kind == "hash":
                return client.hgetall(key)
            if kind == "list":
                return {"items": client.lrange(key, 0, 49)}
            if kind == "set":
                return {"members": list(client.sscan_iter(key, count=50))[:50]}
            if kind == "zset":
                return {"members": client.zrange(key, 0, 49)}
            if kind == "ReJSON-RL":
                raw = client.execute_command("JSON.GET", key)
                parsed = json.loads(raw) if raw else {}
                return parsed if isinstance(parsed, dict) else {"value": parsed}
            return {}

        label = safe_target(target)
        tables = []
        for prefix, keys in sorted(groups.items()):
            def docs(limit, keys=keys):
                for k in keys[: limit or None]:
                    yield {"key": k, **value(k)}
            tables.append(docs_to_table(label, prefix, docs))
        return tables


class CosmosReader(_Base):
    name = "cosmos"
    schemes = ("cosmos", "cosmosdb")

    def open(self, target, open_any=None):
        cosmos = _need("azure.cosmos", "cosmos")
        url = Url(target)
        tls = url.param("tls", "1") not in ("0", "false", "no")  # ?tls=0 only for the local emulator
        endpoint = f"{'https' if tls else 'http'}://{url.host}:{url.port or 443}/"
        cred = os.environ.get("COSMOS_KEY")
        if not cred:
            ident = _need("azure.identity", "cosmos")
            cred = ident.DefaultAzureCredential()
        client = cosmos.CosmosClient(endpoint, credential=cred)
        dbname, _, only = url.path.partition("/")
        dbs = [dbname] if dbname else [d["id"] for d in client.list_databases()]
        label = safe_target(target)
        tables = []
        for d in dbs:
            db = client.get_database_client(d)
            for c in db.list_containers():
                cname = c["id"]
                if only and cname != only:
                    continue

                def docs(limit, db=db, cname=cname):
                    cont = db.get_container_client(cname)
                    q = f"SELECT TOP {int(limit)} * FROM c" if limit else "SELECT * FROM c"
                    for item in cont.query_items(q, enable_cross_partition_query=True):
                        yield {k: v for k, v in item.items() if not k.startswith("_")}
                tables.append(docs_to_table(label, f"{d}.{cname}", docs))
        return tables


class FirestoreReader(_Base):
    """Top-level collections become tables (?collections=users,orders to pick some). Subcollections are not
    walked in 0.1. Uses FIRESTORE_EMULATOR_HOST when set, so it runs against the local emulator too."""
    name = "firestore"
    schemes = ("firestore",)

    def open(self, target, open_any=None):
        fs = _need("google.cloud.firestore", "firestore")
        url = Url(target)
        if not url.host:
            raise ValueError("Firestore targets look like firestore://project or firestore://project/database")
        db = fs.Client(project=url.host, database=url.path or "(default)")
        only = {c.strip() for c in url.param("collections", "").split(",") if c.strip()}
        label = safe_target(target)
        tables = []
        for coll in db.collections():
            if only and coll.id not in only:
                continue
            def docs(limit, coll=coll):
                q = coll.limit(int(limit)) if limit else coll
                for snap in q.stream():
                    yield {"id": snap.id, **(snap.to_dict() or {})}
            tables.append(docs_to_table(label, coll.id, docs))
        return tables

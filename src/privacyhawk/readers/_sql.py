"""Shared base for SQL readers. A subclass says how to connect and how its SQL limits rows;
everything else (listing tables, sampling, read-only) is here."""
from ..model import Table, safe_target
from ._util import Url, scheme_of


class SqlReader:
    name = "sql"
    priority = 10
    schemes: tuple[str, ...] = ()
    quote = ('"', '"')
    limit_style = "limit"   # limit | top | fetch
    random_fn = "RANDOM()"  # how this SQL orders rows at random, for --sampling random
    system_schemas = {"information_schema", "pg_catalog", "sys", "mysql", "performance_schema"}
    tables_sql = ("SELECT table_schema, table_name FROM information_schema.tables "
                  "WHERE table_type IN ('BASE TABLE', 'VIEW') ORDER BY 1, 2")

    def can_open(self, target: str) -> bool:
        return scheme_of(target) in self.schemes

    # --- subclass hooks ---
    def connect(self, url: Url, target: str):
        raise NotImplementedError

    def make_read_only(self, conn):
        pass

    def list_tables(self, conn, url: Url):
        cur = conn.cursor()
        cur.execute(self.tables_sql)
        found = [(r[0], r[1]) for r in cur.fetchall()]
        cur.close()
        only = url.param("schema")
        return [(s, t) for s, t in found
                if str(s).lower() not in self.system_schemas and (not only or str(s).lower() == only.lower())]

    def q(self, ident: str) -> str:
        a, b = self.quote
        return a + str(ident).replace(b, b + b) + b

    def select(self, schema, table, limit):
        name = f"{self.q(schema)}.{self.q(table)}" if schema else self.q(table)
        if limit is None:
            return f"SELECT * FROM {name}"
        n = int(limit)
        if self.limit_style == "top":
            return f"SELECT TOP {n} * FROM {name}"
        if self.limit_style == "fetch":
            return f"SELECT * FROM {name} FETCH FIRST {n} ROWS ONLY"
        return f"SELECT * FROM {name} LIMIT {n}"

    def sample_select(self, schema, table, n: int) -> str:
        name = f"{self.q(schema)}.{self.q(table)}" if schema else self.q(table)
        n = int(n)
        if self.limit_style == "top":
            return f"SELECT TOP {n} * FROM {name} ORDER BY {self.random_fn}"
        if self.limit_style == "fetch":
            return f"SELECT * FROM {name} ORDER BY {self.random_fn} FETCH FIRST {n} ROWS ONLY"
        return f"SELECT * FROM {name} ORDER BY {self.random_fn} LIMIT {n}"

    def relation(self, schema, table) -> str:
        return f"{self.q(schema)}.{self.q(table)}" if schema else self.q(table)

    def _run(self, url, target, sql):
        c = self.connect(url, target)
        try:
            self.make_read_only(c)
            cur = c.cursor()
            cur.execute(sql)
            while True:
                batch = cur.fetchmany(1000)
                if not batch:
                    break
                for row in batch:
                    yield tuple("" if v is None else v for v in row)
            cur.close()
        finally:
            c.close()

    # --- shared ---
    def open(self, target: str, open_any=None) -> list[Table]:
        url = Url(target)
        label = safe_target(target)
        conn = self.connect(url, target)
        try:
            self.make_read_only(conn)
            names = self.list_tables(conn, url)
            meta = []
            for schema, table in names:
                cur = conn.cursor()
                try:
                    cur.execute(self.select(schema, table, 0))
                    cols = [d[0] for d in cur.description]
                    cur.fetchall()
                except Exception as e:  # a table we may not read: report it, keep going
                    meta.append((schema, table, None, f"could not read: {type(e).__name__}: {str(e)[:200]}"))
                    continue
                finally:
                    cur.close()
                meta.append((schema, table, cols, None))
        finally:
            conn.close()

        tables = []
        for schema, table, cols, err in meta:
            if cols is None:
                tables.append(Table(label, f"{schema}.{table}" if schema else str(table), [],
                                    lambda limit: iter(()), err))
                continue

            def rows(limit, schema=schema, table=table):
                return self._run(url, target, self.select(schema, table, limit))

            def sampler(n, seed, schema=schema, table=table):
                return self._run(url, target, self.sample_select(schema, table, n))

            def query(sql):   # read-only connection; used by pushdown plug-ins for counts
                return list(self._run(url, target, sql))

            tables.append(Table(label, f"{schema}.{table}" if schema else str(table), cols, rows,
                                sampler=sampler, meta={"dialect": self.name, "query": query,
                                                       "relation": self.relation(schema, table),
                                                       "quote": self.quote}))
        return tables

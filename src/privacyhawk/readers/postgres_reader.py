import re

from ..model import Table, safe_target as safe_dsn


class PostgresReader:
    name = "postgres"
    priority = 10

    def can_open(self, target: str) -> bool:
        return re.match(r"^postgres(ql)?://", target) is not None

    def open(self, dsn: str, open_any=None) -> list[Table]:
        try:
            import psycopg
            from psycopg import sql
        except ImportError as e:
            raise RuntimeError("PostgreSQL needs psycopg: pip install privacyhawk[postgres]") from e
        label = safe_dsn(dsn)
        with psycopg.connect(dsn, autocommit=True) as con:
            con.execute("SET default_transaction_read_only = on")
            found = con.execute(
                "SELECT table_schema, table_name FROM information_schema.tables "
                "WHERE table_schema NOT IN ('pg_catalog','information_schema') "
                "AND table_type IN ('BASE TABLE','VIEW') ORDER BY 1, 2").fetchall()
            meta = []
            for schema, table in found:
                cols = [r[0] for r in con.execute(
                    "SELECT column_name FROM information_schema.columns WHERE table_schema=%s AND table_name=%s "
                    "ORDER BY ordinal_position", (schema, table)).fetchall()]
                meta.append((schema, table, cols))

        tables = []
        for schema, table, cols in meta:
            def rows(limit, schema=schema, table=table):
                with psycopg.connect(dsn) as c2:
                    c2.execute("SET TRANSACTION READ ONLY")
                    q = sql.SQL("SELECT * FROM {}.{}").format(sql.Identifier(schema), sql.Identifier(table))
                    if limit is not None:
                        q = q + sql.SQL(" LIMIT {}").format(sql.Literal(int(limit)))
                    with c2.cursor(name="privacyhawk_scan") as cur:
                        cur.execute(q)
                        for row in cur:
                            yield tuple("" if v is None else v for v in row)

            def sampler(n, seed, schema=schema, table=table):
                with psycopg.connect(dsn) as c2:
                    c2.execute("SET TRANSACTION READ ONLY")
                    q = sql.SQL("SELECT * FROM {}.{} ORDER BY random() LIMIT {}").format(
                        sql.Identifier(schema), sql.Identifier(table), sql.Literal(int(n)))
                    for row in c2.execute(q):
                        yield tuple("" if v is None else v for v in row)

            def query(text):   # read-only; used by pushdown plug-ins for counts
                with psycopg.connect(dsn) as c2:
                    c2.execute("SET TRANSACTION READ ONLY")
                    return [tuple(r) for r in c2.execute(text).fetchall()]

            rel = '"' + schema.replace('"', '""') + '"."' + table.replace('"', '""') + '"'
            tables.append(Table(label, f"{schema}.{table}", cols, rows, sampler=sampler,
                                meta={"dialect": "postgres", "query": query, "relation": rel, "quote": ('"', '"')}))
        return tables

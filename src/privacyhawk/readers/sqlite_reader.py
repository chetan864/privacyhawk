import sqlite3
from pathlib import Path

from ..model import Table
from ._util import has_ext


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


class SqliteReader:
    name = "sqlite"
    priority = 40

    def can_open(self, target: str) -> bool:
        return target.startswith("sqlite:///") or (has_ext(target, (".db", ".sqlite", ".sqlite3"))
                                                    and Path(target).is_file())

    def open(self, target: str, open_any=None) -> list[Table]:
        path = Path(target[len("sqlite:///"):] if target.startswith("sqlite:///") else target)
        uri = f"file:{path}?mode=ro"
        con = sqlite3.connect(uri, uri=True)
        names = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        tables = []
        for t in names:
            cols = [r[1] for r in con.execute(f"PRAGMA table_info({_q(t)})")]

            def rows(limit, t=t):
                c2 = sqlite3.connect(uri, uri=True)
                sql = f"SELECT * FROM {_q(t)}" + (f" LIMIT {int(limit)}" if limit is not None else "")
                for row in c2.execute(sql):
                    yield tuple("" if v is None else v for v in row)
                c2.close()

            def sampler(n, seed, t=t):
                c2 = sqlite3.connect(uri, uri=True)
                for row in c2.execute(f"SELECT * FROM {_q(t)} ORDER BY random() LIMIT {int(n)}"):
                    yield tuple("" if v is None else v for v in row)
                c2.close()

            tables.append(Table(path.name, t, cols, rows, sampler=sampler))
        con.close()
        return tables

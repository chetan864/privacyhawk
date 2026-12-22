"""Free big-data switches: random sampling (native and reservoir) and parallel table scans."""
from __future__ import annotations

import datetime as dt
import random
import sqlite3

import pytest

from privacyhawk import config, registry as registry_mod, scanner
from privacyhawk.model import Table

AS_OF = dt.date(2026, 12, 22)


def _verhoeff_ok(n):   # build valid Aadhaar numbers with the core's own check
    from privacyhawk.detectors import BUILTIN_CHECKS
    return BUILTIN_CHECKS["aadhaar"](n)


def _aadhaar(rnd):
    while True:
        n = str(rnd.randint(2, 9)) + "".join(str(rnd.randint(0, 9)) for _ in range(11))
        if _verhoeff_ok(n):
            return n


def _rows(n, seed=1):
    rnd = random.Random(seed)
    out = []
    for i in range(n):
        out.append((i, _aadhaar(rnd) if i % 4 == 0 else "", f"user{i}@example.in" if i % 2 == 0 else "",
                    f"note {i}", str(rnd.randint(10**11, 10**12 - 1)), "2019-01-01" if i % 10 == 0 else "2026-06-01"))
    return out


COLS = ["id", "aadhaar_no", "email", "note", "account_no", "created_on"]


def _table(rows, name="t"):
    return Table("mem", name, COLS, lambda limit: iter(rows if limit is None else rows[:limit]))


def _settings(reg, **kw):
    s = config.Settings(region="local")
    for k, v in kw.items():
        setattr(s, k, v)
    s.packs(reg)
    return s


def _by(fs):
    return {(f.table, f.column, f.kind): f for f in fs}


def test_random_sampling_and_parallel_tables_match_serial():
    reg = registry_mod.build()
    rows = _rows(4000)
    tables = [_table(rows, f"t{i}") for i in range(6)]
    a = scanner.scan(tables, _settings(reg), reg, AS_OF)
    b = scanner.scan(tables, _settings(reg, workers=4), reg, AS_OF)
    assert [(f.table, f.column, f.kind, f.hits) for f in a.findings] == [(f.table, f.column, f.kind, f.hits)
                                                                          for f in b.findings]
    r = scanner.scan([_table(rows)], _settings(reg, sampling="random", sample_rows=500), reg, AS_OF)
    kinds = {(f.column, f.kind) for f in r.findings}
    assert ("aadhaar_no", "aadhaar") in kinds and ("email", "email") in kinds
    assert not any(f.column == "account_no" and f.kind == "aadhaar" for f in r.findings)


def test_sqlite_native_random_sample(tmp_path):
    db = tmp_path / "x.db"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE t (" + ", ".join(COLS) + ")")
    c.executemany("INSERT INTO t VALUES (?,?,?,?,?,?)", _rows(3000))
    c.commit()
    c.close()
    reg = registry_mod.build()
    (t,) = reg.open(str(db))
    assert t.sampler is not None
    ids = [r[0] for r in t.sample(200, 7)]
    assert len(ids) == 200 and max(ids) > 1000    # not just the first rows



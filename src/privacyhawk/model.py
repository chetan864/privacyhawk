"""The shared shapes every block speaks: tables in, findings out, and the small interfaces a plug-in
implements. This module imports nothing else from PrivacyHawk, so every block can depend on it and on
nothing else."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterator, Protocol, runtime_checkable

HIGH, MEDIUM, LOW = "high", "medium", "low"
HEADLINE = ("The elephant in your database: personal data nobody has mapped. "
            "PrivacyHawk finds it before the regulator does.")
SENSITIVITIES = (HIGH, MEDIUM, LOW)
SENS_ORDER = {HIGH: 0, MEDIUM: 1, LOW: 2}
LOCAL, GLOBAL, BOTH = "local", "global", "both"


# ---------- what a reader hands over ----------

@dataclass
class Table:
    source: str          # safe to print: must never hold a password
    name: str
    columns: list[str]
    _rows: Callable[[int | None], Iterator[tuple]]
    error: str = ""      # set when a reader could see the table but not read it
    # Optional, for big data. A reader or plug-in may set any of these; the scan uses them when present.
    sampler: Callable[[int, int], Iterator[tuple]] | None = None   # (n, seed) -> a random sample of rows
    profiler: Callable | None = None   # (detectors, settings) -> TableStats, e.g. counted on a Spark cluster
    notes: list = field(default_factory=list)  # things the reader left out, told to the person reading the report
    meta: dict = field(default_factory=dict)   # e.g. {"dialect": "snowflake", "query": fn, "relation": "db.t"}

    def rows(self, limit: int | None = None) -> Iterator[tuple]:
        return self._rows(limit)

    def sample(self, n: int, seed: int = 7) -> Iterator[tuple]:
        """A random sample of about n rows: the reader's own sampling where it has one, otherwise a
        reservoir sample over the first 50 x n rows (so a huge table is never read in full here)."""
        if self.sampler is not None:
            return self.sampler(n, seed)
        import random
        rnd = random.Random(seed)
        keep: list[tuple] = []
        for i, row in enumerate(self.rows(max(n, 1) * 50)):
            if i < n:
                keep.append(row)
            else:
                j = rnd.randint(0, i)
                if j < n:
                    keep[j] = row
        return iter(keep)

    @property
    def full_name(self) -> str:
        return f"{self.source}:{self.name}" if self.name else self.source


# ---------- plug-in interfaces ----------

@runtime_checkable
class Reader(Protocol):
    """Opens one kind of target (a file type, a database URL...) and hands over Tables. Read-only."""
    name: str
    priority: int  # lower is asked first

    def can_open(self, target: str) -> bool: ...
    def open(self, target: str, open_any: Callable[[str], list[Table]]) -> list[Table]: ...


@runtime_checkable
class Detector(Protocol):
    """Finds one kind of identifier in a text value."""
    id: str
    label: str
    sensitivity: str
    priority: int        # lower claims overlapping text first
    chance_pass: bool    # check digit can pass by chance (drop columns where only a few pass)

    def find(self, text: str) -> list[tuple[int, int, str]]: ...
    def fullmatch(self, text: str) -> bool: ...
    def mask(self, value: str) -> str: ...


@runtime_checkable
class Writer(Protocol):
    """Turns a ScanResult into one output file."""
    name: str

    def write(self, result: "ScanResult", out_dir: Path) -> Path | None: ...


@dataclass(frozen=True)
class NameHint:
    """A kind of data found by its column's name (names, birth dates...)."""
    id: str
    label: str
    sensitivity: str
    words: tuple[str, ...]


@dataclass(frozen=True)
class Pack:
    """One law's view: which identifiers and name hints it cares about, and its notes on keeping data."""
    id: str
    scope: str  # LOCAL or GLOBAL
    law: str
    detectors: tuple[str, ...]
    hints: tuple[str, ...]
    retention_note: str = ""
    sensitive_note: str = ""
    children_age: int | None = None  # flag birth dates under this age
    tagline: str = ""                # line shown under the headline when this pack is switched on
    origin: str = "built in"


# ---------- what a scan produces ----------

@dataclass
class Finding:
    table: str
    column: str
    kind: str
    label: str
    sensitivity: str
    scope: str
    laws: list[str]
    evidence: str          # values, free text, column name, your rule
    hits: int = 0
    checked: int = 0
    examples: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    fix: dict = field(default_factory=dict)  # suggested fix: never applied unless the customer opts in
    likelihood: str = ""   # VERY_UNLIKELY .. VERY_LIKELY, Google Sensitive Data Protection's scale (likelihood.py)
    likelihood_why: str = ""

    @property
    def share(self) -> float:
        return self.hits / self.checked if self.checked else 0.0


@dataclass
class RetentionResult:
    table: str
    date_column: str
    keep_days: int
    cutoff: str
    rows_checked: int
    past_due: int
    unreadable_dates: int
    why: str
    candidates: list[tuple[str, str, int]] = field(default_factory=list)  # key, date, days over
    error: str = ""
    fix: dict = field(default_factory=dict)
    date_format: str = ""  # how the dates were read, so a fix reads them the same way


@dataclass
class ScanResult:
    as_of: str
    region: str
    packs: list[Pack]
    sample_rows: int
    threshold: float
    version: str = ""
    tables: list[dict] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    retention: list[RetentionResult] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)   # what was left out, such as files of a kind it can't read
    extra: dict = field(default_factory=dict)      # plug-ins add their results here (JSON-safe), by name
    sections: list = field(default_factory=list)   # plug-ins add report sections: (id, title, html)
    cards: list = field(default_factory=list)      # plug-ins add summary cards: (number, label)


def summary(r: ScanResult) -> dict:
    cols = {(f.table, f.column) for f in r.findings}
    high = {(f.table, f.column) for f in r.findings if f.sensitivity == HIGH}
    by_scope: dict[str, int] = {}
    for f in r.findings:
        by_scope[f.scope] = by_scope.get(f.scope, 0) + 1
    return {
        "tables_scanned": len(r.tables),
        "columns_with_personal_data": len(cols),
        "high_sensitivity_columns": len(high),
        "findings_by_scope": by_scope,
        "rows_past_keep_until": sum(x.past_due for x in r.retention),
        "columns_with_children": sum(1 for f in r.findings if any("under 18" in n for n in f.notes)),
        "errors": len(r.errors),
    }


def safe_target(target: str) -> str:
    """A target with any user name, password, token or query string removed, safe to print in a report.
    Every reader labels its tables with this."""
    from urllib.parse import urlsplit
    if "://" not in target:
        return target
    try:
        u = urlsplit(target)
        if "@" in target.split("://", 1)[1] and u.username is None:
            # a password holding / ? or # moves the end of the address, and would be printed with it
            return f"{target.split('://', 1)[0]}://(address hidden: write / ? # @ in a password as %2F %3F %23 %40)"
        host = u.hostname or ""
        port = f":{u.port}" if u.port else ""
        return f"{u.scheme}://{host}{port}{u.path}"
    except ValueError:
        return target.split("://", 1)[0] + "://(address hidden)"

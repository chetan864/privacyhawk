"""Column statistics for one table: how many non-empty cells, how many hold each identifier, how many are
merely shaped like a check-digit identifier, a few masked examples and a small sample of raw values for the
age check. Stats from separate chunks of a table merge, so the same counting runs on one machine, in threads,
or on a Spark cluster (one partition per chunk) and gives the same answer.

Imports only the detectors' find_all, so it can be shipped to Spark executors."""
from __future__ import annotations

from dataclasses import dataclass, field

from .detectors import find_all

SAMPLE_CAP = 400     # raw values kept per column, only for the children's age check, never written out
EXAMPLE_CAP = 3      # masked examples kept per column and identifier


@dataclass
class TableStats:
    ncols: int
    hits: list[dict] = field(default_factory=list)       # per column: detector id -> cells with a hit
    shapes: list[dict] = field(default_factory=list)     # per column: chance-pass id -> cells shaped like it
    examples: list[dict] = field(default_factory=list)   # per column: detector id -> masked examples
    nonempty: list[int] = field(default_factory=list)
    sample: list[list] = field(default_factory=list)
    rows: int = 0
    exact: bool = False      # True when every row was counted, not a sample
    notes: list = field(default_factory=list)   # how the counts were made, shown on each finding

    def __post_init__(self):
        n = self.ncols
        self.hits = self.hits or [dict() for _ in range(n)]
        self.shapes = self.shapes or [dict() for _ in range(n)]
        self.examples = self.examples or [dict() for _ in range(n)]
        self.nonempty = self.nonempty or [0] * n
        self.sample = self.sample or [[] for _ in range(n)]

    def merge(self, other: "TableStats") -> "TableStats":
        for i in range(self.ncols):
            for k, v in other.hits[i].items():
                self.hits[i][k] = self.hits[i].get(k, 0) + v
            for k, v in other.shapes[i].items():
                self.shapes[i][k] = self.shapes[i].get(k, 0) + v
            for k, v in other.examples[i].items():
                ex = self.examples[i].setdefault(k, [])
                for m in v:
                    if len(ex) < EXAMPLE_CAP and m not in ex:
                        ex.append(m)
            self.nonempty[i] += other.nonempty[i]
            room = SAMPLE_CAP - len(self.sample[i])
            if room > 0:
                self.sample[i].extend(other.sample[i][:room])
        self.rows += other.rows
        for n in other.notes:
            if n not in self.notes:
                self.notes.append(n)
        return self

    def to_dict(self) -> dict:
        return {"ncols": self.ncols, "hits": self.hits, "shapes": self.shapes, "examples": self.examples,
                "nonempty": self.nonempty, "sample": self.sample, "rows": self.rows, "exact": self.exact, "notes": self.notes}

    @classmethod
    def from_dict(cls, d: dict) -> "TableStats":
        return cls(**d)


def profile_rows(rows, ncols: int, dets, keep_sample: bool = True) -> TableStats:
    """Count one chunk of rows. dets: the active detectors (objects with id, find, fullmatch, mask)."""
    st = TableStats(ncols)
    chance = [d for d in dets if d.chance_pass]
    by_id = {d.id: d for d in dets}
    for row in rows:
        st.rows += 1
        for i in range(ncols):
            v = row[i] if i < len(row) else ""
            if v is None or v == "":
                continue
            st.nonempty[i] += 1
            if keep_sample and len(st.sample[i]) < SAMPLE_CAP:
                st.sample[i].append(v if isinstance(v, (str, int, float)) else str(v))
            text = str(v)[:20000]
            cell = text.strip()
            for d in chance:
                pat = getattr(d, "pattern", None)
                if d.fullmatch(cell) or (pat is not None and len(cell) <= 40 and pat.search(cell) is not None):
                    st.shapes[i][d.id] = st.shapes[i].get(d.id, 0) + 1
            for did, found in find_all(text, dets).items():
                st.hits[i][did] = st.hits[i].get(did, 0) + 1
                ex = st.examples[i].setdefault(did, [])
                if len(ex) < EXAMPLE_CAP:
                    for raw in found:
                        m = by_id[did].mask(raw)
                        if len(ex) < EXAMPLE_CAP and m not in ex:
                            ex.append(m)
    return st

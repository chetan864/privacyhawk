import csv
from collections import Counter
from itertools import islice
from pathlib import Path

from ..model import Table
from ._util import has_ext, holds_values, limited, text_encoding

csv.field_size_limit(10_000_000)


class CsvReader:
    name = "csv"
    priority = 50

    def can_open(self, target: str) -> bool:
        return has_ext(target, (".csv", ".tsv")) and Path(target).is_file()

    def open(self, target: str, open_any=None) -> list[Table]:
        path = Path(target)
        enc = text_encoding(path)
        delim = "\t" if path.suffix.lower() == ".tsv" else None

        def lines(f):                       # a stray zero byte makes the csv module stop
            return (x.replace("\0", "") for x in f)

        with open(path, newline="", encoding=enc, errors="replace") as f:
            head = f.read(65536)
        if delim is None:
            try:
                delim = csv.Sniffer().sniff(head, delimiters=",;|\t").delimiter
            except csv.Error:
                delim = max(",;|\t", key=head.count) if enc != "utf-8-sig" else ","
        with open(path, newline="", encoding=enc, errors="replace") as f:
            first = list(islice(csv.reader(lines(f), delimiter=delim), 2000))
        filled = [(i, r) for i, r in enumerate(first) if any(c.strip() for c in r)]
        # The header is the first row as wide as most rows: blank lines and a title line may sit above it.
        usual = Counter(len(r) for _, r in filled).most_common(1)[0][0] if filled else 0
        at, header = next(((i, r) for i, r in filled if len(r) >= usual), (0, []))
        skip = at + 1
        if holds_values(header):
            header, skip = [""] * len(header), at
        width = max([len(header)] + [len(r) for _, r in filled])
        cols = [h.strip() or f"column_{i + 1}" for i, h in enumerate(header + [""] * (width - len(header)))]

        def rows(limit):
            with open(path, newline="", encoding=enc, errors="replace") as f:
                for row in limited(islice(csv.reader(lines(f), delimiter=delim), skip, None), limit):
                    if len(row) > width:            # never drop a cell: what doesn't fit joins the last column
                        row = row[:width - 1] + [" ".join(row[width - 1:])]
                    yield tuple(row) + ("",) * (width - len(row))

        return [Table(path.name, "", cols, rows, meta={"path": str(path)})]

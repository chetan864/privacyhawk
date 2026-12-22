import csv
from pathlib import Path

from ..model import Table
from ._util import has_ext, limited

csv.field_size_limit(10_000_000)


class CsvReader:
    name = "csv"
    priority = 50

    def can_open(self, target: str) -> bool:
        return has_ext(target, (".csv", ".tsv")) and Path(target).is_file()

    def open(self, target: str, open_any=None) -> list[Table]:
        path = Path(target)
        delim = "\t" if path.suffix.lower() == ".tsv" else None
        with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
            head = f.read(65536)
        if delim is None:
            try:
                delim = csv.Sniffer().sniff(head, delimiters=",;|\t").delimiter
            except csv.Error:
                delim = ","
        with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
            header = next(csv.reader(f, delimiter=delim), [])

        def rows(limit):
            with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
                r = csv.reader(f, delimiter=delim)
                next(r, None)
                for row in limited(r, limit):
                    yield tuple(row) + ("",) * (len(header) - len(row))

        return [Table(path.name, "", [h.strip() for h in header], rows, meta={"path": str(path)})]

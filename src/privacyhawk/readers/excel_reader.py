from pathlib import Path

from ..model import Table
from ._util import has_ext, holds_values, limited


class ExcelReader:
    name = "excel"
    priority = 50

    def can_open(self, target: str) -> bool:
        return has_ext(target, (".xlsx", ".xlsm")) and Path(target).is_file()

    def open(self, target: str, open_any=None) -> list[Table]:
        try:
            import openpyxl
        except ImportError as e:  # pragma: no cover
            raise RuntimeError("Excel files need openpyxl: pip install privacyhawk[excel]") from e
        path = Path(target)
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        tables = []
        for ws in wb.worksheets:
            it = ws.iter_rows(values_only=True)
            header = next(it, None)
            if not header:
                continue
            first = 0 if holds_values(header) else 1         # no header row: the first row is somebody's data
            header = header if first else [None] * len(header)
            cols = [str(h).strip() if h is not None else f"column_{i + 1}" for i, h in enumerate(header)]

            def rows(limit, sheet=ws.title, n=len(cols), first=first):
                wb2 = openpyxl.load_workbook(path, read_only=True, data_only=True)
                it2 = wb2[sheet].iter_rows(values_only=True)
                if first:
                    next(it2, None)
                for row in limited(it2, limit):
                    row = tuple("" if v is None else v for v in row)
                    yield row[:n] + ("",) * (n - len(row))
                wb2.close()

            tables.append(Table(path.name, ws.title, cols, rows, meta={"path": str(path)}))
        wb.close()
        return tables

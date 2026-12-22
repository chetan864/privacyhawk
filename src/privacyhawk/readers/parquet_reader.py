from pathlib import Path

from ..model import Table
from ._util import has_ext


class ParquetReader:
    name = "parquet"
    priority = 50

    def can_open(self, target: str) -> bool:
        return has_ext(target, (".parquet",)) and Path(target).is_file()

    def open(self, target: str, open_any=None) -> list[Table]:
        try:
            import pyarrow.parquet as pq
        except ImportError as e:
            raise RuntimeError("Parquet files need pyarrow: pip install privacyhawk[parquet]") from e
        path = Path(target)
        pf = pq.ParquetFile(path)
        cols = pf.schema_arrow.names

        def rows(limit):
            n = 0
            for batch in pf.iter_batches(batch_size=1000):
                for rec in batch.to_pylist():
                    if limit is not None and n >= limit:
                        return
                    n += 1
                    yield tuple("" if rec.get(c) is None else rec.get(c) for c in cols)

        return [Table(path.name, "", cols, rows, meta={"path": str(path)})]

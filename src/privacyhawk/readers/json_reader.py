import json
from pathlib import Path

from ..model import Table
from ._util import has_ext, limited


def _flatten(obj, prefix=""):
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = f"{prefix}.{k}" if prefix else str(k)
            if isinstance(v, dict):
                out.update(_flatten(v, key))
            elif isinstance(v, list):
                out[key] = " ".join(json.dumps(x, ensure_ascii=False) if isinstance(x, (dict, list)) else str(x)
                                    for x in v)
            else:
                out[key] = "" if v is None else v
    return out


class JsonReader:
    name = "json"
    priority = 50

    def can_open(self, target: str) -> bool:
        return has_ext(target, (".json", ".jsonl", ".ndjson")) and Path(target).is_file()

    def open(self, target: str, open_any=None) -> list[Table]:
        path = Path(target)

        def records():
            if path.suffix.lower() in (".jsonl", ".ndjson"):
                with open(path, encoding="utf-8", errors="replace") as f:
                    for line in f:
                        line = line.strip()
                        if line:
                            try:
                                yield _flatten(json.loads(line))
                            except json.JSONDecodeError:
                                continue
            else:
                with open(path, encoding="utf-8", errors="replace") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    data = next((v for v in data.values() if isinstance(v, list)), [data])
                for rec in data:
                    yield _flatten(rec) if isinstance(rec, dict) else {"value": rec}

        cols: list[str] = []
        for rec in limited(records(), 2000):
            for k in rec:
                if k not in cols:
                    cols.append(k)

        def rows(limit):
            for rec in limited(records(), limit):
                yield tuple(rec.get(c, "") for c in cols)

        return [Table(path.name, "", cols, rows, meta={"path": str(path)})]

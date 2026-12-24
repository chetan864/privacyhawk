import json
from pathlib import Path

from ..model import Table
from ._util import has_ext, limited, text_encoding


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


def _table(path, name, records):
    cols: dict = {}
    for rec in limited(records(), 2000):
        cols.update(dict.fromkeys(rec))
    cols = list(cols)

    def rows(limit):
        for rec in limited(records(), limit):
            yield tuple(rec.get(c, "") for c in cols)

    return Table(path.name, name, cols, rows, meta={"path": str(path)})


class JsonReader:
    name = "json"
    priority = 50

    def can_open(self, target: str) -> bool:
        return has_ext(target, (".json", ".jsonl", ".ndjson")) and Path(target).is_file()

    def open(self, target: str, open_any=None) -> list[Table]:
        path = Path(target)
        enc = text_encoding(path)
        if path.suffix.lower() in (".jsonl", ".ndjson"):
            bad = [0]

            def lines():
                bad[0] = 0
                with open(path, encoding=enc, errors="replace") as f:
                    for line in f:
                        line = line.strip()
                        if line:
                            try:
                                rec = json.loads(line)
                            except json.JSONDecodeError:
                                bad[0] += 1
                                continue
                            yield _flatten(rec) if isinstance(rec, dict) else {"value": rec}
            t = _table(path, "", lines)
            if bad[0]:
                t.notes.append(f"{bad[0]} line(s) aren't valid JSON and were left out")
            return [t]

        def load():
            with open(path, encoding=enc, errors="replace") as f:
                return json.load(f)

        def part(key):
            def records():
                data = load()
                if key is not None:
                    data = {k: v for k, v in data.items() if not isinstance(v, list)} if key == "" else data[key]
                for rec in data if isinstance(data, list) else [data]:
                    yield _flatten(rec) if isinstance(rec, dict) else {"value": rec}
            return records

        data = load()
        lists = [k for k, v in data.items() if isinstance(v, list) and v] if isinstance(data, dict) else []
        if not lists:
            return [_table(path, "", part(None))]
        rest = any(not isinstance(v, list) and v not in (None, "") for v in data.values())
        # every list is a table of its own; loose values beside them are one more
        tables = [_table(path, k if len(lists) > 1 else "", part(k)) for k in lists]
        return tables + ([_table(path, "top level", part(""))] if rest else [])

import os
import shutil
import tempfile
import atexit
from urllib.parse import parse_qs, unquote, urlsplit

DATA_EXTS = (".csv", ".tsv", ".json", ".jsonl", ".ndjson", ".xlsx", ".xlsm", ".parquet")
TEXT_EXTS = (".csv", ".tsv", ".jsonl", ".ndjson")


def limited(it, limit):
    for i, row in enumerate(it):
        if limit is not None and i >= limit:
            return
        yield row


def has_ext(target: str, exts) -> bool:
    return "://" not in target and target.lower().endswith(tuple(exts))


def scheme_of(target: str) -> str:
    return target.split("://", 1)[0].lower() if "://" in target else ""


class Url:
    """Parts of a target URL. Secrets may sit in user/password; never print those."""

    def __init__(self, target: str):
        u = urlsplit(target)
        self.scheme = u.scheme.lower()
        self.user = unquote(u.username) if u.username else None
        self.password = unquote(u.password) if u.password else None
        self.host = u.hostname
        self.port = u.port
        self.path = u.path.lstrip("/")
        self.params = {k: v[-1] for k, v in parse_qs(u.query).items()}

    def param(self, name, default=None, env=None):
        if name in self.params:
            return self.params[name]
        if env and os.environ.get(env):
            return os.environ[env]
        return default


def flatten(obj, prefix=""):
    """Nested documents become dotted columns: {"a": {"b": 1}} -> {"a.b": 1}. Lists become one text value."""
    import json
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = f"{prefix}.{k}" if prefix else str(k)
            if isinstance(v, dict):
                out.update(flatten(v, key))
            elif isinstance(v, (list, tuple, set)):
                out[key] = " ".join(json.dumps(x, ensure_ascii=False, default=str) if isinstance(x, (dict, list))
                                    else str(x) for x in v)
            else:
                out[key] = "" if v is None else v
    else:
        out[prefix or "value"] = obj
    return out


def docs_to_table(source, name, docs_fn, sample_for_columns=2000):
    """Build a Table from a function that yields documents (dicts), flattening nested fields."""
    from ..model import Table
    cols: list[str] = []
    for d in limited(docs_fn(sample_for_columns), sample_for_columns):
        for k in flatten(d):
            if k not in cols:
                cols.append(k)

    def rows(limit):
        for d in limited(docs_fn(limit), limit):
            f = flatten(d)
            yield tuple(f.get(c, "") for c in cols)

    return Table(source, name, cols, rows)


_SCRATCH = None


def scratch_dir() -> str:
    """A private temp folder for objects downloaded from cloud storage, removed when PrivacyHawk exits."""
    global _SCRATCH
    if _SCRATCH is None:
        _SCRATCH = tempfile.mkdtemp(prefix="privacyhawk-")
        os.chmod(_SCRATCH, 0o700)
        atexit.register(shutil.rmtree, _SCRATCH, True)
    return _SCRATCH

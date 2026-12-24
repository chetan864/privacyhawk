import codecs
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


def text_encoding(path) -> str:
    """How a text file was saved. Excel's "Unicode Text" and PowerShell write UTF-16, which read as UTF-8 looks empty of data."""
    with open(path, "rb") as f:
        head = f.read(4000)
    if head.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return "utf-16"
    if len(head) > 3 and head.count(0) * 4 > len(head):       # UTF-16 without its mark: every other byte is zero
        return "utf-16-le" if head[1:2] == b"\0" else "utf-16-be"
    return "utf-8-sig"


def holds_values(cells) -> bool:
    """True if a "header" holds someone's details, so it is a first row of data, not names of columns."""
    from ..detectors import BUILTIN_DETECTORS, IDENTIFIERS
    dets = [d for d in BUILTIN_DETECTORS if d.id in IDENTIFIERS]
    return any(d.find(str(c)) for c in cells if c not in (None, "") for d in dets)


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

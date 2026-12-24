"""Settings from privacyhawk.toml: the switch, your own column rules and keep-until rules."""
from __future__ import annotations

import fnmatch
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .packs import DEFAULT_GLOBAL, active_packs


@dataclass
class ColumnRule:
    table: str
    column: str
    treat_as: str


@dataclass
class SkipRule:
    table: str
    column: str


@dataclass
class RetentionRule:
    table: str
    date_column: str
    keep_days: int
    key_column: str = ""
    why: str = ""


@dataclass
class Settings:
    region: str = "both"
    global_packs: tuple[str, ...] = DEFAULT_GLOBAL
    sample_rows: int = 1000
    threshold: float = 0.3
    date_format: str = ""
    examples: bool = True
    sampling: str = "first"     # first | random: which rows the sample takes
    seed: int = 7               # for random sampling, so a re-run picks the same rows
    workers: int = 1            # tables scanned at the same time
    columns: list[ColumnRule] = field(default_factory=list)
    skip: list[SkipRule] = field(default_factory=list)
    retention: list[RetentionRule] = field(default_factory=list)
    pack_dirs: list[str] = field(default_factory=list)
    plugin_config: dict = field(default_factory=dict)  # [sections] plug-ins read, e.g. [tracking], [alerts]
    config_dir: str = "."

    def packs(self, registry):
        return active_packs(self.region, self.global_packs, registry.packs)


def _match(pattern: str, table) -> bool:
    pattern = pattern or "*"
    return any(fnmatch.fnmatchcase(x.lower(), pattern.lower())
               for x in (table.name or table.source, table.full_name, table.source))


def col_match(pattern: str, column: str) -> bool:
    return fnmatch.fnmatchcase(column.lower(), (pattern or "*").lower())


def rules_for(rules, table, column=None):
    return [r for r in rules if _match(r.table, table) and (column is None or col_match(r.column, column))]


def _read(path) -> dict:
    try:
        return tomllib.loads(Path(path).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise ValueError(f"no settings file at {path}") from None
    except UnicodeDecodeError:
        raise ValueError(f"{path} isn't saved as UTF-8. In your editor, choose Save As and the encoding UTF-8") from None
    except tomllib.TOMLDecodeError as e:
        hint = " Windows folders need forward slashes, such as C:/data." if "\\" in Path(path).read_text(encoding="utf-8-sig") else ""
        raise ValueError(f"{path}: {e}.{hint}") from None


def read_pack_dirs(path: str | Path | None) -> list[str]:
    """Pack folders named in the settings file, so the registry can load them before the rest is checked."""
    if not path:
        return []
    raw = _read(path)
    base = Path(path).parent
    return [str((base / d) if not Path(d).is_absolute() else d) for d in raw.get("pack_dirs", [])]


def load(path: str | Path | None, registry) -> Settings:
    s = Settings()
    if not path:
        return s
    raw = _read(path)
    s.pack_dirs = read_pack_dirs(path)
    s.region = str(raw.get("region", s.region)).lower()
    if "global_packs" in raw:
        s.global_packs = tuple(str(x).lower() for x in raw["global_packs"])
    s.sample_rows = int(raw.get("sample_rows", s.sample_rows))
    s.threshold = float(raw.get("threshold", s.threshold))
    s.date_format = str(raw.get("date_format", ""))
    s.examples = bool(raw.get("examples", True))
    s.sampling = str(raw.get("sampling", s.sampling)).lower()
    if s.sampling not in ("first", "random"):
        raise ValueError('sampling must be "first" or "random"')
    s.seed = int(raw.get("seed", s.seed))
    s.workers = max(1, int(raw.get("workers", s.workers)))
    for k, need in (("columns", ("column", "treat_as")), ("skip", ("column",))):
        for c in raw.get(k, []):
            for n in need:
                if n not in c:
                    raise ValueError(f"{path}: every [[{k}]] block needs {n}")
    for c in raw.get("columns", []):
        kind = str(c["treat_as"])
        if kind not in registry.detectors and kind not in registry.hints:
            raise ValueError(f"treat_as {kind!r} is not a known kind; run `privacyhawk kinds` to list them")
        s.columns.append(ColumnRule(str(c.get("table", "*")), str(c["column"]), kind))
    for c in raw.get("skip", []):
        s.skip.append(SkipRule(str(c.get("table", "*")), str(c["column"])))
    for r in raw.get("retention", []):
        for k in ("keep_days", "date_column"):
            if k not in r:
                raise ValueError(f"{path}: every [[retention]] rule needs {k}")
        days = int(r["keep_days"])
        if days <= 0:
            raise ValueError("keep_days must be more than 0")
        s.retention.append(RetentionRule(str(r.get("table", "*")), str(r["date_column"]), days,
                                         str(r.get("key_column", "")), str(r.get("why", ""))))
    known = {"region", "global_packs", "sample_rows", "threshold", "date_format", "examples", "columns", "skip",
             "retention", "pack_dirs", "sampling", "seed", "workers"}
    odd = [k for k in raw if k not in known and not isinstance(raw[k], dict)]
    if odd:                                  # a typo must not pass as if it worked
        import difflib
        near = difflib.get_close_matches(odd[0], sorted(known), 1)
        raise ValueError(f"{path}: no setting called {odd[0]!r}" + (f". Did you mean {near[0]!r}?" if near else ""))
    if s.region not in ("local", "global", "both"):
        raise ValueError(f"{path}: region must be local (India), global or both, not {s.region!r}")
    if not 0 < s.threshold <= 1:
        raise ValueError(f"{path}: threshold must be above 0 and at most 1, such as 0.3")
    if s.sample_rows < 1:
        raise ValueError(f"{path}: sample_rows must be 1 or more")
    s.plugin_config = {k: v for k, v in raw.items() if k not in known and isinstance(v, dict)}
    s.config_dir = str(Path(path).parent)
    s.packs(registry)  # validates the switch
    return s

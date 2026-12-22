"""Country packs as drop-in files, and the Local / Global / Both switch.

A pack is a JSON file. It names the detectors and column-name hints its law cares about and may define new
pattern detectors and hints of its own, so a new country needs no code. Packs are checked when loaded:
a bad pack is refused with a plain reason, never half-loaded. Notes are pointers for a lawyer, not legal advice.

    {
      "id": "br", "scope": "global", "law": "Brazil: LGPD",
      "detectors": ["email", "cpf"], "hints": ["person_name", "dob"],
      "new_detectors": [{"id": "cpf", "label": "Brazil CPF", "sensitivity": "high",
                         "pattern": "\\\\d{3}\\\\.\\\\d{3}\\\\.\\\\d{3}-\\\\d{2}", "check": "cpf"}],
      "retention_note": "..."
    }
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .detectors import RegexDetector
from .model import BOTH, GLOBAL, LOCAL, SENSITIVITIES, NameHint, Pack

DEFAULT_GLOBAL = ("eu", "us", "uk")
_ID = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
_PACK_KEYS = {"id", "scope", "law", "detectors", "hints", "new_detectors", "new_hints", "retention_note",
              "sensitive_note", "children_age", "tagline"}
_DET_KEYS = {"id", "label", "sensitivity", "pattern", "check", "keep_last", "masker", "priority", "chance_pass",
             "note"}


class PackError(ValueError):
    pass


def _need(cond, where, msg):
    if not cond:
        raise PackError(f"{where}: {msg}")


def parse_pack(data: dict, registry, origin: str = "built in") -> tuple[Pack, list, list]:
    """Check one pack and return it with any new detectors and hints it defines. Registers nothing."""
    where = f"pack {data.get('id', '?')} ({origin})"
    _need(isinstance(data, dict), where, "must be a JSON object")
    unknown = set(data) - _PACK_KEYS
    _need(not unknown, where, f"unknown keys {sorted(unknown)}")
    pid = data.get("id", "")
    _need(isinstance(pid, str) and _ID.match(pid), where, "id must be lower-case letters, digits or _")
    _need(data.get("scope") in (LOCAL, GLOBAL), where, "scope must be local or global")
    _need(isinstance(data.get("law"), str) and data["law"].strip(), where, "law is required")

    new_dets = []
    for nd in data.get("new_detectors", []):
        w = f"{where} detector {nd.get('id', '?')}"
        _need(not set(nd) - _DET_KEYS, w, f"unknown keys {sorted(set(nd) - _DET_KEYS)}")
        _need(isinstance(nd.get("id"), str) and _ID.match(nd["id"]), w, "id must be lower-case letters, digits or _")
        _need(nd.get("sensitivity") in SENSITIVITIES, w, "sensitivity must be high, medium or low")
        _need(isinstance(nd.get("label"), str) and nd["label"], w, "label is required")
        try:
            pat = re.compile(nd["pattern"])
        except (KeyError, re.error, TypeError) as e:
            raise PackError(f"{w}: pattern does not compile ({e})") from None
        _need(pat.match("") is None, w, "pattern must not match empty text")
        check = None
        if nd.get("check"):
            check = registry.checks.get(nd["check"])
            _need(check is not None, w, f"unknown check {nd['check']!r}; known: {', '.join(sorted(registry.checks))}")
        new_dets.append(RegexDetector(
            nd["id"], nd["label"], nd["sensitivity"], pat, check, int(nd.get("keep_last", 2)),
            str(nd.get("masker", "default")), int(nd.get("priority", 100)), bool(nd.get("chance_pass", False)),
            str(nd.get("note", "")), origin))

    new_hints = []
    for nh in data.get("new_hints", []):
        w = f"{where} hint {nh.get('id', '?')}"
        _need(isinstance(nh.get("id"), str) and _ID.match(nh["id"]), w, "id must be lower-case letters, digits or _")
        _need(nh.get("sensitivity") in SENSITIVITIES, w, "sensitivity must be high, medium or low")
        words = nh.get("words")
        _need(isinstance(words, list) and words and all(isinstance(x, str) for x in words), w, "words must be a list")
        new_hints.append(NameHint(nh["id"], str(nh.get("label", nh["id"])), nh["sensitivity"],
                                  tuple(x.lower() for x in words)))

    known_dets = set(registry.detectors) | {d.id for d in new_dets}
    known_hints = set(registry.hints) | {h.id for h in new_hints}
    dets = tuple(data.get("detectors", []))
    hints = tuple(data.get("hints", []))
    missing = [d for d in dets if d not in known_dets]
    _need(not missing, where, f"unknown detectors {missing}")
    missing = [h for h in hints if h not in known_hints]
    _need(not missing, where, f"unknown hints {missing}")
    age = data.get("children_age")
    _need(age is None or (isinstance(age, int) and 0 < age < 30), where, "children_age must be a whole number")
    pack = Pack(pid, data["scope"], data["law"].strip(), dets, hints, str(data.get("retention_note", "")),
                str(data.get("sensitive_note", "")), age, str(data.get("tagline", "")), origin)
    return pack, new_dets, new_hints


def load_pack_file(path: Path, registry) -> None:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise PackError(f"pack file {Path(path).name}: {e}") from None
    pack, dets, hints = parse_pack(data, registry, origin=str(path))
    for d in dets:
        registry.add_detector(d)
    for h in hints:
        registry.add_hint(h)
    registry.add_pack(pack)


def load_pack_dir(folder: Path, registry) -> int:
    n = 0
    for p in sorted(Path(folder).glob("*.json")):
        load_pack_file(p, registry)
        n += 1
    return n


# ---------- the switch ----------

def active_packs(region: str, global_packs, available: dict[str, Pack]) -> list[Pack]:
    region = (region or BOTH).lower()
    if region not in (LOCAL, GLOBAL, BOTH):
        raise ValueError(f"region must be local, global or both, not {region!r}")
    gl = [g.strip().lower() for g in (global_packs or DEFAULT_GLOBAL) if g.strip()]
    globals_ = [p.id for p in available.values() if p.scope == GLOBAL]
    for g in gl:
        if g not in available or available[g].scope != GLOBAL:
            raise ValueError(f"unknown global pack {g!r}; choose from {', '.join(globals_)}")
    out = []
    if region in (LOCAL, BOTH):
        out.extend(p for p in available.values() if p.scope == LOCAL)
    if region in (GLOBAL, BOTH):
        out.extend(available[g] for g in gl)
    return out


def detector_ids(packs) -> list[str]:
    seen: list[str] = []
    for p in packs:
        for d in p.detectors:
            if d not in seen:
                seen.append(d)
    return seen


def scope_label(kind_id: str, packs) -> str:
    """Local, Global or Both: which side of the switch cares about this kind of data."""
    scopes = {p.scope for p in packs if kind_id in p.detectors or kind_id in p.hints}
    if scopes == {LOCAL, GLOBAL}:
        return "Both"
    if scopes == {LOCAL}:
        return "Local"
    if scopes == {GLOBAL}:
        return "Global"
    return "Custom"


def laws_for(kind_id: str, packs) -> list[str]:
    return [p.id.upper() for p in packs if kind_id in p.detectors or kind_id in p.hints]

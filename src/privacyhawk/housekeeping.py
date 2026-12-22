"""PrivacyHawk's own outputs must never become a leak. Report folders are private to their owner, marked as
PrivacyHawk's, and can be purged after a set number of days. Only files PrivacyHawk wrote are ever removed."""
from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path

MARKER = ".privacyhawk-report"


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def prepare_out_dir(out: Path) -> Path:
    """Make the report folder readable by its owner only. A new or empty folder is marked as PrivacyHawk's, so
    `privacyhawk purge` may remove it later; a folder that already holds other files is never marked."""
    out = Path(out)
    fresh = not out.exists() or not any(out.iterdir())
    out.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":
        os.chmod(out, 0o700)
    m = out / MARKER
    if fresh and not m.exists():
        m.write_text(json.dumps({"created": _now().isoformat(), "files": []}), encoding="utf-8")
    return out


def record(out: Path) -> None:
    """List every file in a PrivacyHawk report folder in its marker, so purge removes those and nothing else."""
    m = Path(out) / MARKER
    if not m.exists():
        return
    info = json.loads(m.read_text(encoding="utf-8"))
    files = set(info.get("files", []))
    for p in Path(out).rglob("*"):
        if p.is_file() and p.name != MARKER:
            files.add(str(p.relative_to(out)))
            if os.name == "posix":
                os.chmod(p, 0o600)
    info["files"] = sorted(files)
    info["updated"] = _now().isoformat()
    m.write_text(json.dumps(info), encoding="utf-8")


def purge(root: Path, older_than_days: int, keep: Path | None = None, dry_run: bool = False) -> list[Path]:
    """Remove PrivacyHawk report folders under root (one level down, or root itself) older than N days."""
    if older_than_days < 1:
        raise ValueError("older-than must be at least 1 day")
    root = Path(root)
    cutoff = _now() - dt.timedelta(days=older_than_days)
    candidates = [root] + ([p for p in sorted(root.iterdir()) if p.is_dir()] if root.is_dir() else [])
    gone = []
    for d in candidates:
        m = d / MARKER
        if not m.exists() or (keep is not None and d.resolve() == Path(keep).resolve()):
            continue
        try:
            info = json.loads(m.read_text(encoding="utf-8"))
            created = dt.datetime.fromisoformat(info["created"])
        except (ValueError, KeyError, json.JSONDecodeError):
            continue
        if created > cutoff:
            continue
        gone.append(d)
        if dry_run:
            continue
        for rel in info.get("files", []):
            f = (d / rel).resolve()
            if f.is_file() and d.resolve() in f.parents:
                f.unlink()
        m.unlink()
        for sub in sorted((p for p in d.rglob("*") if p.is_dir()), key=lambda p: -len(p.parts)):
            if not any(sub.iterdir()):
                sub.rmdir()
        if not any(d.iterdir()):
            d.rmdir()
    return gone

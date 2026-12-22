"""Runs the chosen writers. Knows only the Writer interface."""
from __future__ import annotations

from pathlib import Path

from .model import ScanResult, summary  # noqa: F401  (summary re-exported for callers)


def write_all(result: ScanResult, out: Path, registry, only: list[str] | None = None) -> dict[str, Path]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, writer in registry.writers.items():
        if only and name not in only:
            continue
        p = writer.write(result, out)
        if p is not None:
            files[name] = p
    return files

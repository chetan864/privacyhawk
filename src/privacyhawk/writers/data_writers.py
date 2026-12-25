"""JSON, CSV data-map and keep-until writers. Depend only on the shared model."""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from ..model import ScanResult, summary


def to_dict(r: ScanResult) -> dict:
    return {
        "tool": "privacyhawk", "version": r.version, "as_of": r.as_of,
        "switch": {"region": r.region,
                   "packs": [{"id": p.id, "scope": p.scope, "law": p.law, "origin": p.origin} for p in r.packs]},
        "sample_rows": r.sample_rows, "threshold": r.threshold,
        "summary": summary(r), "tables": r.tables,
        "findings": [{"table": f.table, "column": f.column, "kind": f.kind, "label": f.label,
                      "sensitivity": f.sensitivity, "scope": f.scope, "laws": f.laws, "evidence": f.evidence,
                      "hits": f.hits, "checked": f.checked, "share": round(f.share, 3),
                      "masked_examples": f.examples, "notes": f.notes, "suggested_fix": f.fix,
                      "likelihood": f.likelihood, "likelihood_why": f.likelihood_why} for f in r.findings],
        "retention": [{"table": x.table, "date_column": x.date_column, "keep_days": x.keep_days,
                       "cutoff": x.cutoff, "rows_checked": x.rows_checked, "past_due": x.past_due,
                       "unreadable_dates": x.unreadable_dates, "why": x.why, "error": x.error, "date_format": x.date_format,
                       "suggested_fix": x.fix}
                      for x in r.retention],
        "errors": r.errors, "not_read": r.notes,
        "extra": r.extra,
        "privacy": "Offline scan. Nothing was sent anywhere. Values in this report are masked.",
    }


def safe_cell(v):
    """Excel runs a cell that starts like a formula. An apostrophe in front makes it plain text."""
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


class JsonWriter:
    name = "json"

    def write(self, r: ScanResult, out_dir: Path) -> Path:
        p = Path(out_dir) / "report.json"
        p.write_text(json.dumps(to_dict(r), indent=2, ensure_ascii=False), encoding="utf-8")
        return p


class CsvMapWriter:
    name = "csv"

    def write(self, r: ScanResult, out_dir: Path) -> Path:
        p = Path(out_dir) / "data-map.csv"
        with open(p, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["table", "column", "what", "sensitivity", "scope", "laws", "found_by", "hits", "checked",
                        "share", "masked_examples", "notes", "suggested_fix", "why", "likelihood"])
            for x in r.findings:
                w.writerow(map(safe_cell, [
                    x.table, x.column, x.label, x.sensitivity, x.scope, " ".join(x.laws), x.evidence, x.hits, x.checked, f"{x.share:.0%}",
                    " | ".join(x.examples), " ".join(x.notes), x.fix.get("summary", ""), " ".join(x.fix.get("reasons", [])), x.likelihood]))
        return p


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")[-60:] or "x"


class FixScriptWriter:
    """Review-only fix scripts, one SQL and one PySpark file per finding. Nothing here is ever run."""
    name = "fixes"

    def write(self, r: ScanResult, out_dir: Path) -> Path | None:
        items = [f for f in r.findings if f.fix] + [x for x in r.retention if x.fix and x.past_due]
        if not items:
            return None
        d = Path(out_dir) / "fix-scripts"
        d.mkdir(exist_ok=True)
        lines = ["SUGGESTED FIXES. PrivacyHawk suggests and never enforces: it has not run any of these.",
                 "Review each script, test it on a copy, take a backup, then run it yourself if you choose to.",
                 ""]
        for i, f in enumerate(items, 1):
            col = getattr(f, "column", "") or getattr(f, "date_column", "")
            stem = f"{i:03d}_{_slug(f.table)}_{_slug(col)}"
            if f.fix.get("sql"):
                (d / f"{stem}.sql").write_text(f.fix["sql"], encoding="utf-8")
            if f.fix.get("pyspark"):
                (d / f"{stem}.py").write_text(f.fix["pyspark"], encoding="utf-8")
            f.fix["script"] = f"fix-scripts/{stem}.sql"
            lines.append(f"{stem}: {f.fix['summary']}")
        (d / "README.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return d


class RetentionWriter:
    name = "retention"

    def write(self, r: ScanResult, out_dir: Path) -> Path | None:
        if not r.retention:
            return None
        p = Path(out_dir) / "past-keep-until.csv"
        with open(p, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["table", "key", "date", "days_past_keep_until"])
            for x in r.retention:
                for key, d, days in x.candidates:
                    w.writerow(map(safe_cell, [x.table, key, d, days]))
        return p

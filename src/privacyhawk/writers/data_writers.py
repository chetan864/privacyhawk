"""JSON, CSV data-map and keep-until writers. Depend only on the shared model."""
from __future__ import annotations

import csv
import json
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
                      "masked_examples": f.examples, "notes": f.notes} for f in r.findings],
        "retention": [{"table": x.table, "date_column": x.date_column, "keep_days": x.keep_days,
                       "cutoff": x.cutoff, "rows_checked": x.rows_checked, "past_due": x.past_due,
                       "unreadable_dates": x.unreadable_dates, "why": x.why, "error": x.error}
                      for x in r.retention],
        "errors": r.errors,
        "privacy": "Offline scan. Nothing was sent anywhere. Values in this report are masked.",
    }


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
                        "share", "masked_examples", "notes"])
            for x in r.findings:
                w.writerow([x.table, x.column, x.label, x.sensitivity, x.scope, " ".join(x.laws), x.evidence,
                            x.hits, x.checked, f"{x.share:.0%}", " | ".join(x.examples), " ".join(x.notes)])
        return p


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
                    w.writerow([x.table, key, d, days])
        return p

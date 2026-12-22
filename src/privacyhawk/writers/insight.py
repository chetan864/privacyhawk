"""Plain-English reading of a scan for people who don't read data maps: a red/amber/green summary, a risk
score with its working shown, the top suggested fixes, and the DPDP timeline. Depends only on the model."""
from __future__ import annotations

import datetime as dt

from ..model import HIGH, MEDIUM, ScanResult

# Most DPDP Rules obligations apply 18 months after the Rules were published (Gazette, 13 Nov 2025).
DPDP_RULES_IN_FORCE = dt.date(2027, 5, 13)
IDS = {"aadhaar", "pan", "card", "passport_in", "passport", "voter_id", "ssn", "nino", "nhs", "nric", "iban",
       "account_number", "abha", "medical_record"}


def _cols(r, pred):
    return {(f.table, f.column) for f in r.findings if pred(f)}


def _systems(cols):
    return {t.rsplit(":", 1)[0] if ":" in t else t for t, _ in cols}


def glance(r: ScanResult) -> list[dict]:
    """Status lines, worst first. Each: level (red|amber|green), headline, detail."""
    out = []
    ids = _cols(r, lambda f: f.kind in IDS and f.evidence in ("values", "your rule"))
    if ids:
        labels = sorted({f.label for f in r.findings if (f.table, f.column) in ids})
        out.append({"level": "red", "headline": f"{', '.join(labels[:3])}{' and more' if len(labels) > 3 else ''} "
                    f"sit in full in {len(ids)} column(s) across {len(_systems(ids))} system(s)",
                    "detail": "Masking or tokenising these is the fastest way to cut risk. Fixes are suggested below."})
    kids = _cols(r, lambda f: any("under" in n and "consent" in n for n in f.notes))
    if kids:
        out.append({"level": "red", "headline": f"Children's birth dates found in {len(kids)} column(s)",
                    "detail": "Children's data needs a parent's verifiable consent under DPDP s.9."})
    past = sum(x.past_due for x in r.retention)
    if past:
        out.append({"level": "red" if past > 1000 else "amber",
                    "headline": f"{past:,} row(s) are past their keep-until date",
                    "detail": "Erasing data you no longer need is required once its purpose is served."})
    free = _cols(r, lambda f: f.evidence == "free text")
    if free:
        out.append({"level": "amber", "headline": f"Personal data is written inside free text in {len(free)} column(s)",
                    "detail": "Notes and messages are often missed by masking; redact them."})
    spread = [g for g in (r.extra.get("tracking") or {}).get("groups", []) if len(g["systems"]) > 1]
    if spread:
        g = max(spread, key=lambda g: len(g["systems"]))
        out.append({"level": "amber", "headline": f"{g['label']} appears in {len(g['systems'])} systems",
                    "detail": "Every copy needs the same protection; fewer copies means less to protect."})
    if r.errors:
        out.append({"level": "amber", "headline": f"{len(r.errors)} source(s) could not be read fully",
                    "detail": "The map may be incomplete; see the end of the report."})
    if not r.findings:
        out.append({"level": "green", "headline": "No personal data found in what was scanned",
                    "detail": "Only the first rows of each table were sampled."})
    elif not any(x["level"] == "red" for x in out):
        out.append({"level": "green", "headline": "No full identifiers or children's data found",
                    "detail": "Keep checking as systems change."})
    return out


def risk(r: ScanResult) -> tuple[int, list[str]]:
    """A 0-100 score with every point explained. Higher is riskier. A guide for priorities, not a rating."""
    parts = []
    high = len(_cols(r, lambda f: f.sensitivity == HIGH and f.evidence != "column name"))
    med = len(_cols(r, lambda f: f.sensitivity == MEDIUM and f.evidence != "column name"))
    hint = len(_cols(r, lambda f: f.evidence == "column name"))
    kids = len(_cols(r, lambda f: any("under" in n and "consent" in n for n in f.notes)))
    past = sum(x.past_due for x in r.retention)
    free = len(_cols(r, lambda f: f.evidence == "free text"))
    score = 0
    for n, each, cap, label in ((high, 6, 42, "high-sensitivity columns"), (med, 2, 16, "medium columns"),
                                (hint, 1, 6, "columns flagged by name"), (kids, 12, 12, "children's data"),
                                (1 if past else 0, 10, 10, "rows past keep-until"), (free, 3, 9, "free-text columns")):
        pts = min(n * each, cap)
        if pts:
            score += pts
            parts.append(f"{label}: {n} → {pts} pts")
    spread = max((len(g["systems"]) for g in (r.extra.get("tracking") or {}).get("groups", [])), default=0)
    if spread > 1:
        pts = min((spread - 1) * 2, 5)
        score += pts
        parts.append(f"widest copy spread: {spread} systems → {pts} pts")
    return min(score, 100), parts


def top_fixes(r: ScanResult, n: int = 5) -> list[dict]:
    order = {"high": 0, "medium": 1, "low": 2}
    seen, out = set(), []
    items = sorted(r.findings, key=lambda f: (order[f.sensitivity], f.evidence == "column name", -f.hits))
    for f in items:
        if not f.fix or f.kind in seen:
            continue
        seen.add(f.kind)
        n_cols = len({(x.table, x.column) for x in r.findings if x.kind == f.kind})
        out.append({"what": f.label, "columns": n_cols, "fix": f.fix["summary"], "sensitivity": f.sensitivity,
                    "why": (f.fix.get("reasons") or [""])[0]})
        if len(out) >= n:
            break
    past = [x for x in r.retention if x.past_due]
    if past and len(out) < n + 1:
        out.insert(min(2, len(out)), {"what": "Rows past keep-until", "columns": len(past),
                                      "fix": past[0].fix.get("summary", "Erase rows past their keep-until date."),
                                      "sensitivity": "medium",
                                      "why": (past[0].fix.get("reasons") or [""])[0]})
    return out[:n]


def deadline(today: dt.date | None = None) -> str:
    today = today or dt.date.today()
    days = (DPDP_RULES_IN_FORCE - today).days
    if days > 0:
        return (f"Most DPDP Rules duties apply from about {DPDP_RULES_IN_FORCE:%d %b %Y} "
                f"({days} days away), 18 months after the Rules were published in Nov 2025.")
    return "Most DPDP Rules duties have applied since May 2027."

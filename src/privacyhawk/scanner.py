"""The scan: sample each column, recognise personal data, and check keep-until rules.

Knows only the shared model, the settings and the registry's interfaces: no reader, detector, pack or
writer is imported here by name."""
from __future__ import annotations

import datetime as dt

from . import __version__
from .config import Settings, col_match, rules_for
from .detectors import IDENTIFIERS, hints_for, mask
from .profile import profile_rows
from .model import HIGH, SENS_ORDER, Finding, RetentionResult, ScanResult, Table
from .packs import detector_ids, laws_for, scope_label

# A hint is not needed when a value detector already proves the column (a passport column found by value).
_HINT_COVERED_BY = {"passport": ("passport_in",), "medical_record": ("abha", "abha_address"),
                    "diagnosis_code": ("icd10",), "address": ("abha_address",)}

_DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d.%m.%Y", "%d %b %Y", "%d-%b-%Y", "%Y%m%d"]


def parse_date(v, fmt: str = "") -> dt.date | None:
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    s = str(v).strip()
    if not s:
        return None
    if fmt:
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            return None
    head = s[:10] if len(s) >= 10 and s[4:5] == "-" else s
    for f in _DATE_FORMATS:
        try:
            return dt.datetime.strptime(head, f).date()
        except ValueError:
            continue
    return None


def _age(born: dt.date, on: dt.date) -> int:
    return on.year - born.year - ((on.month, on.day) < (born.month, born.day))


def scan_table(table: Table, settings: Settings, as_of: dt.date, registry) -> list[Finding]:
    packs = settings.packs(registry)
    dets = [registry.detectors[d] for d in detector_ids(packs)]
    hint_objs = [registry.hints[h] for h in dict.fromkeys(h for p in packs for h in p.hints)]
    child_ages = [p.children_age for p in packs if p.children_age]
    n = len(table.columns)
    if table.profiler is not None:
        st = table.profiler(dets, settings)
    else:
        rows = (table.sample(settings.sample_rows, settings.seed) if settings.sampling == "random"
                else table.rows(settings.sample_rows))
        st = profile_rows(rows, n, dets)
    hits, shapes, examples, nonempty, sample = st.hits, st.shapes, st.examples, st.nonempty, st.sample

    out: list[Finding] = []
    tname = table.full_name

    def has(col, kind):
        return any(f.column == col and f.kind == kind for f in out)

    for i, col in enumerate(table.columns):
        if any(col_match(r.column, col) for r in rules_for(settings.skip, table)):
            continue
        strong = set()
        for did, h in sorted(hits[i].items(), key=lambda kv: -kv[1]):
            det = registry.detectors[did]
            share = h / nonempty[i] if nonempty[i] else 0
            shaped = shapes[i].get(did, 0)
            if nonempty[i] and shaped / nonempty[i] >= 0.5 and h / shaped < 0.5:
                # Same-shaped numbers where only a few pass the check digit passed by chance
                # (account numbers, order ids). Not that identifier.
                continue
            evidence = "values" if share >= settings.threshold else "free text"
            if evidence == "values":
                strong.add(did)
            f = Finding(tname, col, did, det.label, det.sensitivity, scope_label(did, packs), laws_for(did, packs),
                        evidence, h, nonempty[i], examples[i].get(did, []) if settings.examples else [])
            if evidence == "free text":
                f.notes.append("Found inside text, not as a column of its own. Mask it or move it out of free text.")
            if st.exact:
                f.notes.append(f"Counted over all {st.rows:,} rows, not a sample.")
            f.notes.extend(st.notes)
            note = getattr(det, "note", "")
            if note:
                f.notes.append(note[0].upper() + note[1:] + ".")
            out.append(f)
        for rule in rules_for(settings.columns, table, col):
            kind = rule.treat_as
            if has(col, kind):
                continue
            obj = registry.detectors.get(kind) or registry.hints.get(kind)
            f = Finding(tname, col, kind, obj.label, obj.sensitivity, scope_label(kind, packs), laws_for(kind, packs),
                        "your rule", hits[i].get(kind, 0), nonempty[i],
                        examples[i].get(kind, []) if settings.examples else [])
            f.notes.append("You marked this column in privacyhawk.toml.")
            out.append(f)
        for hint in hints_for(col, hint_objs):
            if any(c in strong for c in _HINT_COVERED_BY.get(hint.id, ())) or has(col, hint.id):
                continue
            f = Finding(tname, col, hint.id, hint.label, hint.sensitivity, scope_label(hint.id, packs),
                        laws_for(hint.id, packs), "column name", 0, nonempty[i])
            f.notes.append("Flagged by the column's name. Check what it holds.")
            out.append(f)

        # Children's data: birth dates under the age any active pack names.
        if child_ages and has(col, "dob"):
            limit = max(child_ages)
            dates = [d for d in (parse_date(v, settings.date_format) for v in sample[i]) if d]
            minors = sum(1 for d in dates if 0 <= _age(d, as_of) < limit)
            if minors:
                laws = ", ".join(p.id.upper() for p in packs if p.children_age)
                for f in out:
                    if f.column == col and f.kind == "dob":
                        f.notes.append(f"{minors} of {len(dates)} sampled birth dates are under {limit}. "
                                       f"Children's data needs verifiable parental consent ({laws}).")
                        f.sensitivity = HIGH
    from .likelihood import apply as rate_likelihood
    rate_likelihood(out, settings.threshold)
    return out


def check_retention(table: Table, rule, settings: Settings, as_of: dt.date, key_is_personal: bool,
                    max_candidates: int = 100_000) -> RetentionResult:
    cutoff = as_of - dt.timedelta(days=rule.keep_days)
    res = RetentionResult(table.full_name, rule.date_column, rule.keep_days, cutoff.isoformat(), 0, 0, 0, rule.why,
                          date_format=settings.date_format)
    cols_lower = [c.lower() for c in table.columns]
    try:
        di = cols_lower.index(rule.date_column.lower())
    except ValueError:
        res.error = f"no column named {rule.date_column}"
        return res
    ki = cols_lower.index(rule.key_column.lower()) if rule.key_column and rule.key_column.lower() in cols_lower else None
    for n, row in enumerate(table.rows(None)):
        res.rows_checked += 1
        raw = row[di] if di < len(row) else ""
        d = parse_date(raw, settings.date_format)
        if d is None:
            if str(raw).strip():
                res.unreadable_dates += 1
            continue
        if d < cutoff:
            res.past_due += 1
            if len(res.candidates) < max_candidates:
                key = str(row[ki]) if ki is not None else f"row {n + 1}"
                if ki is not None and key_is_personal:
                    key = mask(key, 3)
                res.candidates.append((key, d.isoformat(), (cutoff - d).days))
    return res


def _safe_names(tables: list[Table], registry) -> None:
    """Names go into every report, so a name that holds somebody's number or address is masked. Two columns with one name get
    different names, so neither is lost."""
    dets = [d for k, d in registry.detectors.items() if k in IDENTIFIERS]

    def safe(name):
        for d in dets:
            for _, _, raw in d.find(name):
                name = name.replace(raw, d.mask(raw))
        return name
    for t in tables:
        t.source, t.name, seen, cols = safe(str(t.source)), safe(str(t.name)), set(), []
        for c in t.columns:
            base = c = safe(str(c))
            n = 1
            while c.lower() in seen:
                n += 1
                c = f"{base} ({n})"
            seen.add(c.lower())
            cols.append(c)
        t.columns = cols


def _scan_one(table: Table, settings: Settings, registry, as_of: dt.date):
    """Everything about one table: (findings, table row, keep-until results, errors). Never raises."""
    errors: list[str] = []
    if table.error:
        return None, None, [], [f"{table.full_name}: {table.error}"]
    try:
        fs = scan_table(table, settings, as_of, registry)
    except Exception as e:  # one bad table shouldn't stop the map
        return None, None, [], [f"{table.full_name}: {type(e).__name__}: {e}"]
    entry = {"table": table.full_name, "columns": len(table.columns),
             "personal_columns": len({f.column for f in fs})}
    ret = []
    for rule in rules_for(settings.retention, table):
        key_personal = any(f.column.lower() == (rule.key_column or "").lower() for f in fs)
        try:
            counter = table.meta.get("retention_counter")
            ret.append(counter(rule, settings, as_of, key_personal) if counter
                       else check_retention(table, rule, settings, as_of, key_personal))
        except Exception as e:
            errors.append(f"{table.full_name} keep-until check: {type(e).__name__}: {e}")
    return fs, entry, ret, errors


def scan(tables: list[Table], settings: Settings, registry, as_of: dt.date | None = None) -> ScanResult:
    as_of = as_of or dt.date.today()
    packs = settings.packs(registry)
    result = ScanResult(as_of.isoformat(), settings.region, packs, settings.sample_rows, settings.threshold,
                        __version__)
    _safe_names(tables, registry)
    result.notes = [f"{t.full_name}: {n}" for t in tables for n in t.notes]
    tables = [t for t in tables if t.columns or t.error or not t.notes]
    if settings.workers > 1 and len(tables) > 1:
        # Tables are read in parallel by a bounded pool; results keep the order the tables were given in.
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(settings.workers, len(tables))) as pool:
            outcomes = list(pool.map(lambda t: _scan_one(t, settings, registry, as_of), tables))
    else:
        outcomes = [_scan_one(t, settings, registry, as_of) for t in tables]
    for fs, entry, ret, errs in outcomes:
        result.errors.extend(errs)
        if fs is None:
            continue
        result.findings.extend(fs)
        result.tables.append(entry)
        result.retention.extend(ret)
    for rule in settings.retention:                  # a keep-until rule with a typo in it would otherwise pass unseen
        if not any(rules_for([rule], t) for t in tables):
            result.errors.append(f"keep-until rule for table {rule.table!r}: no table with that name was scanned")
    result.findings.sort(key=lambda f: (SENS_ORDER[f.sensitivity], f.table, f.column, f.kind))
    return result

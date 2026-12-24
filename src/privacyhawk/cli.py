"""privacyhawk command line. The outer shell: builds the registry, then hands work to the scanner and writers."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

from . import __version__, config, demo, housekeeping, registry as registry_mod, remediation, report, scanner
from .model import safe_target, summary

INIT_CONFIG = """# PrivacyHawk settings. Everything here is optional.
region = "both"                     # local (India, DPDP) | global | both
global_packs = ["eu", "us", "uk"]   # any global pack: eu, us, uk, sg, or your own
sample_rows = 1000                  # rows read per table to recognise columns
threshold = 0.3                     # share of values that must match to call it a column of that kind
# pack_dirs = ["packs"]             # folders of extra country packs (JSON), relative to this file

# Mark a column PrivacyHawk can't recognise by itself. `privacyhawk kinds` lists the kinds.
# [[columns]]
# table = "customers"
# column = "customer_ref"
# treat_as = "phone_in"

# Leave a column out of the map.
# [[skip]]
# table = "*"
# column = "order_id"

# Keep-until rule: list rows older than keep_days. PrivacyHawk never deletes anything.
# [[retention]]
# table = "customers"
# date_column = "last_active"
# keep_days = 1095
# key_column = "customer_id"
# why = "Erase after 3 years of inactivity"
"""

LEVELS = {"high": 0, "medium": 1, "low": 2}


def _registry(a, cfg_path=None):
    dirs = config.read_pack_dirs(cfg_path) + list(getattr(a, "packs_dir", None) or [])
    reg = registry_mod.build(pack_dirs=dirs)
    for w in reg.warnings:
        print(f"  note: {w}", file=sys.stderr)
    return reg


def _day(text, what) -> dt.date:
    try:
        return dt.date.fromisoformat(text)
    except ValueError:
        raise ValueError(f"{what} must be a date written like 2026-12-31, not {text!r}") from None


def _cmd_scan(a) -> int:
    reg = _registry(a, a.config)
    s = config.load(a.config, reg)
    if a.region:
        s.region = a.region
    if a.global_packs:
        s.global_packs = tuple(x.strip() for x in a.global_packs.split(",") if x.strip())
    if a.sample is not None:
        if a.sample < 1:
            raise ValueError("--sample must be 1 or more")
        s.sample_rows = a.sample
    if getattr(a, "sampling", None):
        s.sampling = a.sampling
    if getattr(a, "workers", None):
        s.workers = max(1, a.workers)
    if a.no_examples:
        s.examples = False
    s.packs(reg)
    as_of = _day(a.as_of, "--as-of") if a.as_of else dt.date.today()
    if Path(a.out).exists() and not Path(a.out).is_dir():
        raise ValueError(f"--out must be a folder, and {a.out} is a file")
    tables, errors = [], []
    for t in a.targets:
        try:
            tables.extend(reg.open(t))
        except Exception as e:
            msg = str(e).replace(t, safe_target(t))
            errors.append(f"{safe_target(t)}: {type(e).__name__}: {msg}")
    for p in reg.run_hooks("before_scan", tables, s, a, reg):   # e.g. big-data plug-ins add profilers
        print(f"  note: a plug-in could not prepare the scan: {p}", file=sys.stderr)
    r = scanner.scan(tables, s, reg, as_of)
    r.errors[:0] = errors
    remediation.attach(r, s)
    for p in reg.run_hooks("after_scan", tables, r, s, a, reg):
        print(f"  note: a plug-in could not finish: {p}", file=sys.stderr)
    out = housekeeping.prepare_out_dir(Path(a.out))
    files = report.write_all(r, out, reg)
    unfinished = reg.run_hooks("after_write", r, out, files, s, a, reg)
    for p in unfinished:                    # the audit log and alerts run here, so this can't end as a success
        print(f"  ERROR: a step after the scan failed: {p}", file=sys.stderr)
    housekeeping.record(out)
    if getattr(a, "keep_reports_days", None):
        gone = housekeeping.purge(out.parent, a.keep_reports_days, keep=out)
        if gone:
            print(f"  removed {len(gone)} PrivacyHawk report folder(s) older than {a.keep_reports_days} days")
    sm = summary(r)
    print(f"PrivacyHawk {__version__} · switch: {s.region} ({', '.join(p.id.upper() for p in r.packs)})")
    print(f"  {sm['tables_scanned']} tables, {sm['columns_with_personal_data']} columns with personal data, "
          f"{sm['high_sensitivity_columns']} high sensitivity")
    if r.retention:
        print(f"  {sm['rows_past_keep_until']:,} rows past their keep-until date")
    for n, label in r.cards:
        print(f"  {n} {label}")
    if sm["columns_with_children"]:
        print(f"  {sm['columns_with_children']} column(s) hold children's data")
    for e in r.errors:
        print(f"  could not scan {e}", file=sys.stderr)
    for n in r.notes:
        print(f"  left out: {n}")
    if "html" in files:
        print(f"  report: {files['html']}")
    if a.fail_on:
        worst = min((LEVELS[f.sensitivity] for f in r.findings), default=9)
        if worst <= LEVELS[a.fail_on]:
            return 2
    return 1 if unfinished or r.errors and not r.findings else 0


def _cmd_kinds(a) -> int:
    reg = _registry(a)
    print("Recognised by their values:")
    for d in reg.detectors.values():
        packs = [p.id for p in reg.packs.values() if d.id in p.detectors]
        print(f"  {d.id:12} {d.label:32} {d.sensitivity:7} packs: {', '.join(packs) or '-'}")
    print("Recognised by column name:")
    for h in reg.hints.values():
        packs = [p.id for p in reg.packs.values() if h.id in p.hints]
        print(f"  {h.id:12} {h.label:32} {h.sensitivity:7} packs: {', '.join(packs) or '-'}")
    return 0


def _cmd_packs(a) -> int:
    reg = _registry(a)
    for p in reg.packs.values():
        print(f"{p.id:4} {p.scope:6} {p.law}  [{p.origin}]")
    return 0


def _cmd_plugins(a) -> int:
    reg = _registry(a)
    o = reg.origins
    print("Readers:  " + ", ".join(f"{k} [{o.get(('reader', k), 'built in')}]" for k in reg.readers))
    print("Writers:  " + ", ".join(f"{k} [{o.get(('writer', k), 'built in')}]" for k in reg.writers))
    print("Checks:   " + ", ".join(reg.checks))
    print(f"Detectors: {len(reg.detectors)}   Hints: {len(reg.hints)}   Packs: {', '.join(reg.packs)}")
    return 0


def _cmd_init(a) -> int:
    p = Path(a.path)
    if p.exists() and not a.force:
        print(f"{p} already exists (use --force to replace it)", file=sys.stderr)
        return 1
    p.write_text(INIT_CONFIG, encoding="utf-8")
    print(f"wrote {p}")
    return 0


def _cmd_purge(a) -> int:
    gone = housekeeping.purge(Path(a.root), a.older_than, dry_run=a.dry_run)
    verb = "would remove" if a.dry_run else "removed"
    for p in gone:
        print(f"  {verb} {p}")
    print(f"{verb} {len(gone)} PrivacyHawk report folder(s) older than {a.older_than} days "
          "(only folders PrivacyHawk made; nothing else is touched)")
    return 0


def _cmd_feedback(a) -> int:
    from .app import feedback_path
    p = feedback_path()
    items = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []
    if a.action == "show":
        by = {}
        for x in items:
            by.setdefault(x["label"] or x["kind"], {"right": 0, "wrong": 0})[x["verdict"]] += 1
        for k, v in sorted(by.items(), key=lambda kv: -kv[1]["wrong"]):
            print(f"  {k:36} right {v['right']:>4}   not right {v['wrong']:>4}")
        print(f"{len(items)} mark(s), kept in {p}. Nothing has been sent.")
        return 0
    Path(a.out).write_text(json.dumps({"tool": "privacyhawk", "version": __version__, "feedback": items,
                                       "note": "Masked examples and your notes only. Send it only if you choose to."},
                                      indent=2), encoding="utf-8")
    print(f"wrote {a.out} with {len(items)} mark(s). It holds masked examples and your notes only; "
          "read it before you share it. PrivacyHawk sends nothing itself.")
    return 0


def _cmd_demo(a) -> int:
    d = demo.make(Path(a.data))
    print(f"made-up sample data in {d}")
    ns = argparse.Namespace(targets=[str(d)], config=str(d / "privacyhawk.toml"), region=a.region,
                            global_packs=None, sample=None, no_examples=False, as_of="2026-12-22",
                            out=a.out, fail_on=None, packs_dir=None, keep_reports_days=None)
    for opt in registry_mod.build().scan_options:  # plug-in options keep their defaults in the demo
        sub = argparse.ArgumentParser(add_help=False)
        opt(sub)
        for k, v in vars(sub.parse_args([])).items():
            setattr(ns, k, v)
    return _cmd_scan(ns)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="privacyhawk",
                                 description="Find personal data in your files and databases. Offline.")
    ap.add_argument("--version", action="version", version=f"privacyhawk {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def packs_opt(p):
        p.add_argument("--packs-dir", action="append", help="folder of extra country packs (JSON); repeatable")
        return p

    sc = packs_opt(sub.add_parser("scan", help="scan files, folders, databases and cloud stores"))
    sc.add_argument("targets", nargs="+")
    sc.add_argument("--region", choices=["local", "global", "both"], help="the switch (default: both)")
    sc.add_argument("--global-packs", help="comma list of global packs (default eu,us,uk)")
    sc.add_argument("--config", "-c", help="privacyhawk.toml")
    sc.add_argument("--out", "-o", default="privacyhawk-report")
    sc.add_argument("--sample", type=int, help="rows to read per table (default 1000)")
    sc.add_argument("--sampling", choices=["first", "random"], help="take the first rows or a random sample")
    sc.add_argument("--workers", type=int, help="tables to scan at the same time (default 1)")
    sc.add_argument("--as-of", help="date for keep-until and age checks, YYYY-MM-DD (default today)")
    sc.add_argument("--no-examples", action="store_true", help="leave even masked examples out of reports")
    sc.add_argument("--keep-reports-days", type=int, metavar="N",
                    help="after this scan, delete PrivacyHawk report folders beside it older than N days")
    sc.add_argument("--fail-on", choices=["high", "medium", "low"], help="exit 2 if anything this sensitive is found")
    sc.set_defaults(fn=_cmd_scan)

    packs_opt(sub.add_parser("kinds", help="list what PrivacyHawk recognises")).set_defaults(fn=_cmd_kinds)
    packs_opt(sub.add_parser("packs", help="list the country packs")).set_defaults(fn=_cmd_packs)
    packs_opt(sub.add_parser("plugins", help="list every reader, writer and pack plugged in")).set_defaults(
        fn=_cmd_plugins)
    it = sub.add_parser("init", help="write a starter privacyhawk.toml")
    it.add_argument("path", nargs="?", default="privacyhawk.toml")
    it.add_argument("--force", action="store_true")
    it.set_defaults(fn=_cmd_init)
    dm = sub.add_parser("demo", help="make invented sample data and scan it")
    dm.add_argument("--data", default="privacyhawk-demo-data")
    dm.add_argument("--out", default="privacyhawk-demo-report")
    dm.add_argument("--region", choices=["local", "global", "both"])
    dm.set_defaults(fn=_cmd_demo)

    ap_ = sub.add_parser("app", help="open the PrivacyHawk app in your browser (runs on this computer only)")
    ap_.add_argument("--reports", default="privacyhawk-reports", help="folder for the app's reports")
    ap_.add_argument("--port", type=int, default=0)
    ap_.add_argument("--no-browser", action="store_true")
    ap_.set_defaults(fn=lambda a: __import__("privacyhawk.app", fromlist=["main"]).main(a))

    from .server import setup as api_setup
    api_setup(sub)

    fb = sub.add_parser("feedback", help="see or export your Right / Not right marks (kept on this computer)")
    fb.add_argument("action", choices=["show", "export"])
    fb.add_argument("--out", default="privacyhawk-feedback.json")
    fb.set_defaults(fn=_cmd_feedback)

    pu = sub.add_parser("purge", help="delete PrivacyHawk's own report folders older than N days")
    pu.add_argument("root", nargs="?", default=".", help="folder that holds report folders (default: here)")
    pu.add_argument("--older-than", type=int, required=True, metavar="DAYS")
    pu.add_argument("--dry-run", action="store_true", help="list what would go, delete nothing")
    pu.set_defaults(fn=_cmd_purge)

    # Plug-ins (Pro, Enterprise, your own) add scan options and commands. Build the registry quietly once.
    try:
        reg = registry_mod.build()
    except Exception:  # a broken pack must not stop --help
        reg = None
    if reg is not None:
        for opt in reg.scan_options:
            opt(sc)
        for name, (help_, setup, run) in reg.commands.items():
            p = sub.add_parser(name, help=help_)
            setup(p)
            p.set_defaults(fn=lambda args, run=run: run(args, _registry(args)))

    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except KeyboardInterrupt:
        print("\nprivacyhawk: stopped", file=sys.stderr)
        return 130
    except Exception as e:  # noqa: BLE001  a customer gets one line that says what to correct
        if os.environ.get("PRIVACYHAWK_DEBUG"):
            raise
        what = f"no file or folder at {e.filename}" if isinstance(e, FileNotFoundError) and e.filename else f"{e}" if isinstance(e, (ValueError, OSError)) \
            else f"{type(e).__name__}: {e}. Set PRIVACYHAWK_DEBUG=1 to see where"
        print(f"privacyhawk: {what}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

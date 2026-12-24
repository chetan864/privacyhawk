"""`privacyhawk api`: find personal data from your pipelines, forms or data catalogue, over an HTTP API you run yourself.

Callers can send text or rows, or name a source the owner allowed. They can't send a database address. Every value comes back masked."""
from __future__ import annotations

import dataclasses

from . import __version__, config, registry as registry_mod, remediation, scanner
from .apihost import ApiError, Route, add_arguments, need, rows, serve
from .detectors import find_all
from .model import Table, safe_target, summary
from .packs import detector_ids, laws_for, scope_label


def routes(reg, base, sources=None):
    sources = sources or {}

    def settings(body):
        region = body.get("region") or base.region
        if region not in ("local", "global", "both"):
            raise ApiError(400, "'region' must be local (India), global or both")
        return dataclasses.replace(base, region=region)

    def result(tables, s):
        r = scanner.scan(tables, s, reg)
        remediation.attach(r, s)
        return {"summary": summary(r), "findings": [dataclasses.asdict(f) for f in r.findings], "errors": r.errors}

    def text(body, q):
        value, s = need(body, "text", str, "the text to check"), settings(body)
        packs = s.packs(reg)
        found = find_all(value, [reg.detectors[d] for d in detector_ids(packs)])
        return {"found": bool(found), "personal_data": [
            {"kind": k, "label": reg.detectors[k].label, "sensitivity": reg.detectors[k].sensitivity, "scope": scope_label(k, packs),
             "laws": laws_for(k, packs), "count": len(v), "masked": [reg.detectors[k].mask(x) for x in v[:5]]} for k, v in found.items()]}

    def check_rows(body, q):
        data = rows(body, "rows")
        cols = list(dict.fromkeys(str(k) for r in data for k in r))
        t = Table("api", str(body.get("name") or "rows")[:200], cols,
                  lambda limit=None: iter([tuple("" if r.get(c) is None else r.get(c) for c in cols) for r in data[:limit]]))
        return result([t], settings(body))

    def scan(body, q):
        name = need(body, "source", str, "a name from GET /v1/sources")
        if name not in sources:
            raise ApiError(404, "no source called %r. GET /v1/sources lists them" % name)
        try:
            tables = reg.open(sources[name])
        except Exception as e:                   # the address can hold a password, so only the error's type is told
            raise ApiError(502, "couldn't open %s (%s)" % (name, type(e).__name__)) from None
        return result(tables, settings(body))

    def listed(body, q):
        return {"sources": sorted(sources)}

    def kinds(body, q):
        return {"kinds": [{"id": d.id, "label": d.label, "sensitivity": d.sensitivity} for d in reg.detectors.values()]}

    return [
        Route("POST", "/v1/check-text", "Find personal data in a piece of text", text, {"text": "Call me on 98765 43210 or asha@example.in", "region": "both"}),
        Route("POST", "/v1/check-rows", "Find personal data in rows you send, with the law and a suggested fix", check_rows,
              {"name": "signups", "rows": [{"name": "Asha", "email": "asha@example.in"}, {"name": "Ravi", "email": "ravi@example.in"}]}),
        Route("GET", "/v1/sources", "The sources the owner allowed with --source", listed),
        Route("POST", "/v1/scan", "Scan one of those sources", scan, {"source": "crm"}),
        Route("GET", "/v1/kinds", "Every kind of personal data it recognises", kinds),
    ]


def _run(a):
    import sys
    reg = registry_mod.build(pack_dirs=config.read_pack_dirs(a.config))
    sources = {}
    for s in a.source or []:
        name, eq, target = s.partition("=")
        if not (name and eq and target):
            print("privacyhawk: --source looks like  crm=exports/crm  (got %s)" % safe_target(s), file=sys.stderr)
            return 1
        sources[name] = target
    return serve("privacyhawk", __version__, routes(reg, config.load(a.config, reg), sources), a)


def setup(sub):
    p = sub.add_parser("api", help="run an HTTP API on this computer, so your own systems can use PrivacyHawk")
    p.add_argument("--source", action="append", metavar="NAME=ADDRESS", help="a folder or database that callers may scan by name; repeat for more")
    p.add_argument("--config", help="your privacyhawk.toml")
    add_arguments(p, 8707)
    p.set_defaults(fn=_run)

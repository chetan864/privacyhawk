"""PrivacyHawk app: a local web app with buttons, for people who don't use a command line.

`privacyhawk app` starts it on this computer only (127.0.0.1), opens the browser, and walks through a first
scan step by step. Nothing leaves the machine. Connection details typed in stay in this process's memory
and are never written to a report, a log or the screen. Only pages opened with this session's secret link
can use it."""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import secrets
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

from . import __version__, config, housekeeping, registry as registry_mod, remediation, report, scanner
from .model import safe_target, summary
from .theme import CSS, LOGO

SOURCES = [
    ("folder", "A folder of files", "C:\\Data\\exports  or  /data/exports", "CSV, Excel, JSON, Parquet and SQLite files inside it"),
    ("file", "One file", "customers.xlsx", "CSV, Excel, JSON, Parquet or SQLite"),
    ("postgres", "PostgreSQL", "postgresql://reader:PASSWORD@host:5432/crm", "Also RDS, Aurora, Azure, Cloud SQL, AlloyDB"),
    ("mysql", "MySQL / MariaDB", "mysql://reader:PASSWORD@host:3306/crm", ""),
    ("sqlserver", "SQL Server / Azure SQL", "sqlserver://reader:PASSWORD@host:1433/crm", ""),
    ("oracle", "Oracle", "oracle://reader:PASSWORD@host:1521/ORCLPDB1", ""),
    ("snowflake", "Snowflake (beta)", "snowflake://reader@account/DB?warehouse=WH", "Password in SNOWFLAKE_PASSWORD"),
    ("bigquery", "BigQuery (beta)", "bigquery://project/dataset", "Uses your Google sign-in"),
    ("databricks", "Databricks (beta)", "databricks://host/sql/1.0/warehouses/ID", "Token in DATABRICKS_TOKEN"),
    ("mongodb", "MongoDB", "mongodb://reader:PASSWORD@host:27017/app", ""),
    ("s3", "Amazon S3", "s3://bucket/prefix", "Uses your AWS credentials"),
    ("azure", "Azure Blob / ADLS", "az://account/container/prefix", "Uses your Azure sign-in"),
    ("gcs", "Google Cloud Storage", "gs://bucket/prefix", "Uses your Google sign-in"),
]


def _e(x) -> str:
    return html.escape(str(x), quote=True)


class State:
    def __init__(self, reports: Path):
        self.token = secrets.token_urlsafe(24)
        self.reports = reports
        self.jobs: dict[str, dict] = {}
        self.lock = threading.Lock()


def feedback_path() -> Path:
    return Path(os.environ.get("PRIVACYHAWK_HOME", Path.home() / ".privacyhawk")) / "feedback.jsonl"


def save_feedback(item: dict) -> dict:
    """Kept on this machine. Holds the finding's kind, its masked examples and your note, never a raw value."""
    rec = {"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "kind": str(item.get("kind", ""))[:40], "label": str(item.get("label", ""))[:80],
           "verdict": "right" if item.get("verdict") == "right" else "wrong",
           "note": str(item.get("note", ""))[:500], "masked_examples": [str(x)[:60] for x in item.get("examples", [])][:3],
           "version": __version__}
    p = feedback_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


def run_scan(state: State, job: str, targets: list[str], region: str):
    j = state.jobs[job]
    try:
        reg = registry_mod.build()
        s = config.Settings(region=region)
        tables, errors = [], []
        for t in targets:
            j["step"] = f"Reading {safe_target(t)}"
            try:
                tables.extend(reg.open(t))
            except Exception as ex:
                errors.append(f"{safe_target(t)}: {type(ex).__name__}: {str(ex).replace(t, safe_target(t))[:300]}")
        j["step"] = f"Recognising personal data in {len(tables)} table(s)"
        r = scanner.scan(tables, s, reg, dt.date.today())
        r.errors[:0] = errors
        remediation.attach(r, s)
        ns = type("Args", (), {"targets": targets, "lineage": None, "no_match": False, "match_rows": None,
                               "salt_file": None, "compare_to": None, "audit": False})()
        j["step"] = "Following where it travels" if reg.hooks.get("after_scan") else "Writing the report"
        reg.run_hooks("after_scan", tables, r, s, ns, reg)
        name = dt.datetime.now().strftime("%Y-%m-%d_%H%M%S")
        out = housekeeping.prepare_out_dir(state.reports / name)
        report.write_all(r, out, reg)
        reg.run_hooks("after_write", r, out, {}, s, ns, reg)
        housekeeping.record(out)
        from .writers.insight import glance, risk
        j.update(done=True, report=name, summary=summary(r), glance=glance(r), risk=risk(r)[0],
                 dashboard=(out / "dashboard.html").exists(), errors=r.errors,
                 findings=[{"i": i, "table": f.table, "column": f.column, "kind": f.kind, "label": f.label,
                            "sensitivity": f.sensitivity, "examples": f.examples, "fix": f.fix.get("summary", "")}
                           for i, f in enumerate(r.findings[:40])])
    except Exception as ex:  # shown to the user, without the connection string
        msg = str(ex)
        for t in targets:
            msg = msg.replace(t, safe_target(t))
        j.update(done=True, error=f"{type(ex).__name__}: {msg[:400]}")


def page(state: State) -> str:
    opts = "".join(f'<option value="{_e(k)}" data-ph="{_e(ph)}" data-help="{_e(h)}">{_e(lbl)}</option>'
                   for k, lbl, ph, h in SOURCES)
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark"><title>PrivacyHawk</title><style>{CSS}{APP_CSS}</style></head><body>
<div class="top"><div class="wrap"><div class="brand">{LOGO}PrivacyHawk</div><span class="chip">Local app · v{_e(__version__)}</span>
<div class="spacer"></div><span class="chip">Runs on this computer only. Nothing is sent anywhere.</span></div></div>
<main class="wrap app">
<aside class="steps"><ol>
<li class="on" data-s="1"><b>Where is your data?</b><span>Pick a source</span></li>
<li data-s="2"><b>Check the connection</b><span>Read-only test</span></li>
<li data-s="3"><b>Choose the laws</b><span>Local, Global or Both</span></li>
<li data-s="4"><b>Scan</b><span>Usually a few minutes</span></li>
<li data-s="5"><b>See what to do</b><span>Suggested fixes</span></li></ol>
<p class="muted"><small>PrivacyHawk only reads. It suggests fixes and never changes your data unless you choose to.</small></p></aside>
<section class="pane" id="s1"><div class="kicker">Step 1 of 5</div><h1>Where is your personal data?</h1>
<p class="tagline">Choose the kind of source, then paste its address. A read-only account is best: PrivacyHawk never writes.</p>
<label>Kind of source</label><select id="kind">{opts}</select>
<label>Address</label><input id="target" autocomplete="off" spellcheck="false">
<p class="muted" id="help"></p>
<div class="list" id="list"></div>
<div class="row"><button class="btn" id="add">Add another source</button><div class="spacer"></div>
<button class="btn primary" id="to2">Continue</button></div>
<p class="muted"><small>Addresses stay in this app's memory and are never shown in reports; passwords are cut from every label.
Prefer environment variables for passwords where the source supports them.</small></p></section>
<section class="pane hide" id="s2"><div class="kicker">Step 2 of 5</div><h1>Check the connection</h1>
<p class="tagline">PrivacyHawk lists the tables it can see, to show it can read them. It reads no rows yet.</p>
<div id="tests"></div><div class="row"><button class="btn" data-back="1">Back</button><div class="spacer"></div>
<button class="btn" id="test">Test again</button><button class="btn primary" id="to3">Continue</button></div></section>
<section class="pane hide" id="s3"><div class="kicker">Step 3 of 5</div><h1>Which laws should it check?</h1>
<p class="tagline">Local looks for India's identifiers under the DPDP Act. Global adds the EU, US, UK and Singapore. Both does all of them.</p>
<div class="cards3"><button class="choice" data-r="local"><b>Local</b><span>India · DPDP Act 2023 and Rules 2025: Aadhaar, PAN, UPI, mobile...</span></button>
<button class="choice" data-r="global"><b>Global</b><span>EU GDPR, US, UK GDPR, Singapore PDPA: SSN, NI, NHS, IBAN, NRIC...</span></button>
<button class="choice on" data-r="both"><b>Both</b><span>Everything above. Best for firms with customers in and outside India.</span></button></div>
<div class="row"><button class="btn" data-back="2">Back</button><div class="spacer"></div><button class="btn primary" id="scan">Start the scan</button></div></section>
<section class="pane hide" id="s4"><div class="kicker">Step 4 of 5</div><h1>Scanning</h1>
<p class="tagline">PrivacyHawk reads a sample of each table, recognises personal data by its values, and checks each law.</p>
<div class="progress"><div class="bar"></div></div><p id="step" class="muted">Starting…</p></section>
<section class="pane hide" id="s5"><div class="kicker">Step 5 of 5</div><h1>What we found</h1>
<div id="result"></div></section>
</main><script>const TOKEN={json.dumps(state.token)};{APP_JS}</script></body></html>"""


APP_CSS = """
.app{display:grid;grid-template-columns:260px 1fr;gap:40px;padding-top:36px}
@media (max-width:860px){.app{grid-template-columns:1fr}.steps{display:none}}
.steps ol{list-style:none;margin:0;padding:0;counter-reset:s}.steps li{counter-increment:s;position:relative;padding:10px 0 10px 40px;color:var(--text-3)}
.steps li:before{content:counter(s);position:absolute;left:0;top:10px;width:26px;height:26px;border-radius:50%;display:grid;place-items:center;
 border:1px solid var(--line-2);font-size:12px;font-weight:600;background:var(--panel)}
.steps li b{display:block;color:var(--text-2);font-weight:600}.steps li span{font-size:12.5px}
.steps li.on:before{background:var(--accent);border-color:var(--accent);color:#fff}.steps li.on b{color:var(--text)}
.steps li.done:before{content:"✓";background:var(--green-soft);color:var(--green);border-color:transparent}
.pane{animation:fade .25s ease}.hide{display:none}@keyframes fade{from{opacity:0;transform:translateY(4px)}to{opacity:1}}
.kicker{color:var(--accent);font-weight:600;font-size:12px;letter-spacing:.06em;text-transform:uppercase}
label{display:block;font-weight:600;font-size:13px;margin:18px 0 6px}
select,input,textarea{width:100%;font:14px var(--sans);color:var(--text);background:var(--panel);border:1px solid var(--line-2);border-radius:10px;
 padding:10px 12px;outline:none;transition:border .15s,box-shadow .15s}
select:focus,input:focus,textarea:focus{border-color:var(--accent);box-shadow:0 0 0 4px var(--accent-soft)}
.row{display:flex;gap:10px;align-items:center;margin-top:22px}.spacer{flex:1}
.list{display:grid;gap:8px;margin-top:12px}.src{display:flex;align-items:center;gap:10px;background:var(--panel);border:1px solid var(--line);
 border-radius:10px;padding:10px 12px}.src code{flex:1;background:none;border:0}.src button{border:0;background:none;color:var(--text-3);cursor:pointer}
.cards3{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-top:18px}@media (max-width:860px){.cards3{grid-template-columns:1fr}}
.choice{text-align:left;background:var(--panel);border:1px solid var(--line);border-radius:var(--r);padding:16px;cursor:pointer;color:var(--text);
 font:inherit;transition:all .15s ease;box-shadow:var(--shadow)}.choice b{display:block;font-size:16px;margin-bottom:4px}
.choice span{color:var(--text-3);font-size:13px}.choice.on{border-color:var(--accent);box-shadow:0 0 0 4px var(--accent-soft)}
.progress{height:8px;background:var(--panel-2);border-radius:99px;overflow:hidden;margin:24px 0 10px;border:1px solid var(--line)}
.bar{height:100%;width:30%;background:linear-gradient(90deg,var(--accent),#8e5bd6);border-radius:99px;animation:slide 1.4s ease-in-out infinite}
@keyframes slide{0%{transform:translateX(-100%)}100%{transform:translateX(340%)}}
.test{display:flex;gap:10px;align-items:center;padding:12px 14px;border:1px solid var(--line);border-radius:10px;background:var(--panel);margin:8px 0}
.test .dot{width:9px;height:9px;border-radius:50%;background:var(--text-3)}.test.ok .dot{background:var(--green)}.test.bad .dot{background:var(--red)}
.fbrow{display:flex;gap:6px;margin-top:6px}.fbrow button{border:1px solid var(--line);background:var(--panel);border-radius:8px;padding:2px 10px;cursor:pointer;color:var(--text-2)}
.fbrow button.on{border-color:var(--accent);color:var(--accent)}
"""

APP_JS = r"""
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
let targets=[], region='both', job=null;
function post(p,b){return fetch(p,{method:'POST',headers:{'Content-Type':'application/json','X-Token':TOKEN},body:JSON.stringify(b)}).then(r=>r.json());}
function go(n){$$('.pane').forEach(p=>p.classList.add('hide'));$('#s'+n).classList.remove('hide');
 $$('.steps li').forEach(li=>{const s=+li.dataset.s;li.classList.toggle('on',s===n);li.classList.toggle('done',s<n);});window.scrollTo(0,0);}
function hint(){const o=$('#kind').selectedOptions[0];$('#target').placeholder=o.dataset.ph;$('#help').textContent=o.dataset.help;}
$('#kind').addEventListener('change',hint);hint();
function safe(t){return t.replace(/\/\/([^@\/]*)@/,'//***@').replace(/\?.*$/,'');}
function draw(){$('#list').innerHTML=targets.map((t,i)=>`<div class="src"><code>${safe(t).replace(/</g,'&lt;')}</code><button data-x="${i}" title="Remove">✕</button></div>`).join('');
 $$('[data-x]').forEach(b=>b.onclick=()=>{targets.splice(+b.dataset.x,1);draw();});}
function take(){const v=$('#target').value.trim();if(v){targets.push(v);$('#target').value='';draw();}}
$('#add').onclick=take;
$('#to2').onclick=()=>{take();if(!targets.length){$('#target').focus();return;}go(2);test();};
$$('[data-back]').forEach(b=>b.onclick=()=>go(+b.dataset.back));
async function test(){$('#tests').innerHTML=targets.map(t=>`<div class="test"><span class="dot"></span><code>${safe(t).replace(/</g,'&lt;')}</code><span class="muted">checking…</span></div>`).join('');
 const r=await post('/api/test',{targets});$('#tests').innerHTML=r.results.map(x=>`<div class="test ${x.ok?'ok':'bad'}"><span class="dot"></span><div><code>${x.label}</code><br><small class="muted">${x.message}</small></div></div>`).join('');}
$('#test').onclick=test;$('#to3').onclick=()=>go(3);
$$('.choice').forEach(c=>c.onclick=()=>{$$('.choice').forEach(x=>x.classList.remove('on'));c.classList.add('on');region=c.dataset.r;});
$('#scan').onclick=async()=>{go(4);const r=await post('/api/scan',{targets,region});job=r.job;poll();};
async function poll(){const r=await fetch('/api/status?job='+job,{headers:{'X-Token':TOKEN}}).then(r=>r.json());
 if(!r.done){$('#step').textContent=r.step||'Working…';setTimeout(poll,800);return;}
 if(r.error){$('#result').innerHTML=`<div class="rag red"><span class="dot"></span><div><b>The scan stopped</b><p>${r.error}</p></div></div><div class="row"><button class="btn" onclick="go(1)">Start again</button></div>`;go(5);return;}
 const base='/reports/'+encodeURIComponent(r.report)+'/';const s=r.summary;
 const lvl=r.risk>=60?'red':r.risk>=25?'amber':'green';
 $('#result').innerHTML=`<div class="kpis"><div class="kpi ${lvl}"><b>${r.risk}</b><span>risk score</span></div><div class="kpi"><b>${s.columns_with_personal_data}</b><span>columns with personal data</span></div><div class="kpi"><b>${s.high_sensitivity_columns}</b><span>high-sensitivity</span></div><div class="kpi"><b>${s.rows_past_keep_until}</b><span>rows past keep-until</span></div></div>
 <div class="glance">${r.glance.map(g=>`<div class="rag ${g.level}"><span class="dot"></span><div><b>${g.headline}</b><p>${g.detail}</p></div></div>`).join('')}</div>
 <div class="row"><a class="btn primary" href="${base}${r.dashboard?'dashboard.html':'summary.html'}?t=${TOKEN}" target="_blank">Open ${r.dashboard?'the dashboard':'the leader summary'}</a>
 <a class="btn" href="${base}report.html?t=${TOKEN}" target="_blank">Full report</a><a class="btn" href="${base}summary.html?t=${TOKEN}" target="_blank">One-page summary (print to PDF)</a></div>
 <h2>Was each finding right?</h2><p class="muted">Your answers stay on this computer and help us improve. Sending them is up to you.</p>
 <div class="tablewrap"><table><thead><tr><th>Where</th><th>What</th><th>Suggested fix</th><th>Right?</th></tr></thead><tbody>
 ${r.findings.map(f=>`<tr><td><code>${f.table.replace(/</g,'&lt;')}.${f.column.replace(/</g,'&lt;')}</code></td><td>${f.label}<br><span class="pill ${f.sensitivity}">${f.sensitivity}</span></td><td>${f.fix}</td>
 <td><div class="fbrow" data-i="${f.i}"><button data-v="right">Right</button><button data-v="wrong">Not right</button></div><input placeholder="Optional note" data-n="${f.i}"></td></tr>`).join('')}</tbody></table></div>`;
 $$('.fbrow button').forEach(b=>b.onclick=async()=>{const i=+b.parentNode.dataset.i,f=r.findings.find(x=>x.i===i);
  await post('/api/feedback',{kind:f.kind,label:f.label,examples:f.examples,verdict:b.dataset.v,note:$(`[data-n="${i}"]`).value});
  b.parentNode.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b));});
 go(5);}
"""


def make_handler(state: State):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # never log requests: they could hold an address
            pass

        def _ok_origin(self) -> bool:
            host = self.headers.get("Host", "")
            return host.startswith(("127.0.0.1:", "localhost:"))

        def _authed(self) -> bool:
            q = parse_qs(urlsplit(self.path).query)
            return self.headers.get("X-Token") == state.token or q.get("t", [""])[0] == state.token

        def _send(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else (json.dumps(body) if ctype == "application/json" else body).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype + ("; charset=utf-8" if "text" in ctype or "json" in ctype else ""))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; "
                             "script-src 'unsafe-inline'; connect-src 'self'; img-src 'self' data:")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if not self._ok_origin() or not self._authed():
                return self._send(403, "Open PrivacyHawk from the link it printed when it started.", "text/plain")
            path = urlsplit(self.path).path
            if path == "/":
                return self._send(200, page(state), "text/html")
            if path == "/api/status":
                job = parse_qs(urlsplit(self.path).query).get("job", [""])[0]
                return self._send(200, state.jobs.get(job, {"done": True, "error": "unknown job"}))
            if path.startswith("/reports/"):
                f = (state.reports / path[len("/reports/"):].replace("%20", " ")).resolve()
                if state.reports.resolve() not in f.parents or not f.is_file():
                    return self._send(404, "not found", "text/plain")
                ctype = {".html": "text/html", ".json": "application/json", ".csv": "text/csv",
                         ".sql": "text/plain", ".py": "text/plain", ".txt": "text/plain"}.get(f.suffix, "application/octet-stream")
                return self._send(200, f.read_bytes(), ctype)
            return self._send(404, "not found", "text/plain")

        def do_POST(self):
            if not self._ok_origin() or self.headers.get("X-Token") != state.token:
                return self._send(403, {"error": "forbidden"})
            body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 200_000)) or b"{}")
            path = urlsplit(self.path).path
            if path == "/api/test":
                reg = registry_mod.build()
                out = []
                for t in body.get("targets", [])[:20]:
                    try:
                        n = len(reg.open(t))
                        out.append({"label": _e(safe_target(t)), "ok": True,
                                    "message": f"Connected. {n} table(s) or file(s) found."})
                    except Exception as ex:
                        out.append({"label": _e(safe_target(t)), "ok": False,
                                    "message": _e(f"{type(ex).__name__}: {str(ex).replace(t, safe_target(t))[:300]}")})
                return self._send(200, {"results": out})
            if path == "/api/scan":
                job = secrets.token_hex(6)
                state.jobs[job] = {"done": False, "step": "Starting"}
                threading.Thread(target=run_scan, args=(state, job, list(body.get("targets", []))[:20],
                                                        body.get("region", "both")), daemon=True).start()
                return self._send(200, {"job": job})
            if path == "/api/feedback":
                save_feedback(body)
                return self._send(200, {"saved": True})
            return self._send(404, {"error": "not found"})

    return H


def serve(reports: Path, port: int = 0, open_browser: bool = True):
    reports = Path(reports)
    reports.mkdir(parents=True, exist_ok=True)
    state = State(reports)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(state))
    url = f"http://127.0.0.1:{httpd.server_port}/?t={quote(state.token)}"
    return httpd, state, url


def main(args) -> int:
    httpd, state, url = serve(Path(args.reports), args.port)
    print(f"PrivacyHawk app is running on this computer only: {url}")
    print("Keep this window open while you use it. Press Ctrl+C to stop.")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0

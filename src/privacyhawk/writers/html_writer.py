"""HTML report and one-page leader summary. Depend only on the shared model, the theme and the plain-English
reading in insight.py."""
from __future__ import annotations

import datetime as dt
import html
from pathlib import Path

from ..model import HEADLINE, ScanResult, summary
from ..theme import CSS, LOGO
from .insight import deadline, glance, risk, top_fixes


def _e(x) -> str:
    return html.escape(str(x), quote=True)


_JS = """
document.querySelectorAll('.seg button').forEach(b=>b.addEventListener('click',()=>{
 document.querySelectorAll('.seg button').forEach(x=>x.classList.remove('on'));b.classList.add('on');
 const v=b.dataset.v;document.querySelectorAll('tr[data-scope]').forEach(r=>{
  r.style.display=(v==='all'||r.dataset.scope===v)?'':'none';});}));
document.querySelectorAll('[data-fb]').forEach(b=>b.addEventListener('click',()=>{
 const id=b.closest('[data-finding]').dataset.finding, v=b.dataset.fb;
 const all=JSON.parse(localStorage.getItem('privacyhawk-feedback')||'{}');
 all[id]={verdict:v,at:new Date().toISOString(),note:all[id]&&all[id].note||''};
 localStorage.setItem('privacyhawk-feedback',JSON.stringify(all));
 b.parentNode.querySelectorAll('[data-fb]').forEach(x=>x.classList.toggle('on',x===b));}));
"""

_EXTRA_CSS = """
.fb{display:inline-flex;gap:4px;margin-top:6px}.fb button{border:1px solid var(--line);background:var(--panel);color:var(--text-3);
 border-radius:7px;padding:1px 8px;cursor:pointer;font-size:12px}.fb button.on{color:var(--accent);border-color:var(--accent)}
"""


def _page(title: str, body: str, js: str = "") -> str:
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>{_e(title)}</title><style>{CSS}{_EXTRA_CSS}</style></head><body>{body}{('<script>' + js + '</script>') if js else ''}</body></html>"""


def _fix(fix: dict) -> str:
    if not fix:
        return ""
    why = "".join(f"<li>{_e(x)}</li>" for x in fix.get("reasons", []))
    script = f' · <a href="{_e(fix["script"])}">script</a>' if fix.get("script") else ""
    return (f'<b>{_e(fix["summary"])}</b><details><summary>Why and how</summary><ul>{why}</ul>'
            f'<p class="muted"><small>{_e(fix.get("opt_in", ""))}{script} · '
            f'<a href="{_e(fix.get("docs", ""))}">fix guide</a></small></p></details>')


def _top(r: ScanResult, title: str) -> str:
    return (f'<div class="top"><div class="wrap"><div class="brand">{LOGO}PrivacyHawk</div>'
            f'<span class="chip">{_e(title)}</span><div class="spacer"></div>'
            f'<span class="chip">Switch: {_e(r.region.capitalize())} · {_e(", ".join(p.id.upper() for p in r.packs))}</span>'
            f'<span class="chip">As of {_e(r.as_of)}</span></div></div>')


def _glance_html(r: ScanResult) -> str:
    return "".join(f'<div class="rag {_e(g["level"])}"><span class="dot"></span><div><b>{_e(g["headline"])}</b>'
                   f'<p>{_e(g["detail"])}</p></div></div>' for g in glance(r))


def render_html(r: ScanResult) -> str:
    s = summary(r)
    score, working = risk(r)
    lines = list(dict.fromkeys(p.tagline for p in r.packs if p.tagline))
    taglines = "".join(f"<span>{_e(t)}</span>" for t in lines)
    rows = []
    for f in r.findings:
        rows.append(
            f'<tr data-scope="{_e(f.scope)}" data-finding="{_e(f.table)}|{_e(f.column)}|{_e(f.kind)}">'
            f'<td><code>{_e(f.table)}</code></td><td><code>{_e(f.column)}</code></td>'
            f'<td>{_e(f.label)}<br><span class="pill {_e(f.sensitivity)}">{_e(f.sensitivity.capitalize())}</span> '
            f'<span class="pill {_e(f.scope)}">{_e(f.scope)}</span></td>'
            f'<td><span class="muted">{_e(" ".join(f.laws))}</span></td>'
            f'<td>{_e(f.evidence)}' + (f'<br><small class="muted">{f.hits:,} of {f.checked:,} values</small>' if f.hits else "")
            + (f'<br><small class="muted" title="{_e(f.likelihood_why)}">{_e(f.likelihood.replace("_", " ").lower())}</small>'
               if f.likelihood else "")
            + f'</td><td><code>{_e(" | ".join(f.examples)) or "-"}</code></td><td class="notes">{_e(" ".join(f.notes))}'
            f'<div class="fb" title="Was this finding right? Saved in this browser only.">'
            f'<button data-fb="right">Right</button><button data-fb="wrong">Not right</button></div></td>'
            f'<td class="fix">{_fix(f.fix)}</td></tr>')
    ret_rows = []
    for x in r.retention:
        ret_rows.append(
            f"<tr><td><code>{_e(x.table)}</code></td><td><code>{_e(x.date_column)}</code></td><td>{x.keep_days:,} days"
            f"</td><td>{_e(x.cutoff)}</td><td><b>{x.past_due:,}</b> <span class='muted'>of {x.rows_checked:,}</span></td>"
            f"<td class='notes'>{_e(x.error or x.why)}"
            + (f" {x.unreadable_dates} dates could not be read." if x.unreadable_dates else "") + "</td>"
            f"<td class='fix'>{_fix(x.fix) if x.past_due else ''}</td></tr>")
    pack_notes = "".join(f"<li><b>{_e(p.id.upper())}</b> · {_e(p.law)}: {_e(p.retention_note)} "
                         f"<span class='muted'>{_e(p.sensitive_note)}</span></li>" for p in r.packs)
    errors = "".join(f"<li><code>{_e(e)}</code></li>" for e in r.errors)
    left_out = "".join(f"<li><code>{_e(e)}</code></li>" for e in r.notes)
    sections = "".join(f'<section id="{_e(sid)}"><h2>{_e(title)}</h2>{body}</section>' for sid, title, body in r.sections)
    cards = "".join(f'<div class="kpi"><b>{_e(n)}</b><span>{_e(label)}</span></div>' for n, label in r.cards)
    level = "red" if score >= 60 else "amber" if score >= 25 else "green"
    body = f"""{_top(r, "Data map")}<main class="wrap">
<div class="hero"><div class="kicker">Personal data map</div><h1>Where your personal data lives</h1>
<p class="tagline">{_e(HEADLINE)}{taglines}</p></div>
<div class="kpis">
<div class="kpi {level}"><b>{score}</b><span>risk score (0-100)</span></div>
<div class="kpi"><b>{s['tables_scanned']:,}</b><span>tables scanned</span></div>
<div class="kpi"><b>{s['columns_with_personal_data']:,}</b><span>columns with personal data</span></div>
<div class="kpi {'red' if s['high_sensitivity_columns'] else ''}"><b>{s['high_sensitivity_columns']:,}</b><span>high-sensitivity columns</span></div>
<div class="kpi {'amber' if s['rows_past_keep_until'] else ''}"><b>{s['rows_past_keep_until']:,}</b><span>rows past keep-until</span></div>
<div class="kpi {'red' if s['columns_with_children'] else ''}"><b>{s['columns_with_children']:,}</b><span>columns with children's data</span></div>
{cards}</div>
<h2>At a glance</h2><div class="glance">{_glance_html(r)}</div>
<p class="muted"><small>Risk score working: {_e("; ".join(working) or "nothing found")}. A guide to priorities, not a rating.
Leader summary: <a href="summary.html">summary.html</a>.</small></p>
<div class="notice">PrivacyHawk suggests and never enforces. Every fix below is a recommendation with its reason and a script to review; nothing changes unless you choose to apply it.</div>
<h2>Where personal data lives</h2>
<div class="seg" role="tablist"><button class="on" data-v="all">All</button><button data-v="Local">Local</button>
<button data-v="Global">Global</button><button data-v="Both">Both</button></div>
<div class="tablewrap"><table><thead><tr><th>Table</th><th>Column</th><th>What</th><th>Laws</th>
<th>Found by</th><th>Masked examples</th><th>Notes</th><th>Suggested fix</th></tr></thead><tbody>
{''.join(rows) or '<tr><td colspan="8">No personal data found.</td></tr>'}</tbody></table></div>
{sections}
<h2>Keep-until checks</h2>
{('<div class="tablewrap"><table><thead><tr><th>Table</th><th>Date column</th><th>Keep for</th><th>Cutoff</th><th>Rows past it</th><th>Notes</th><th>Suggested fix</th></tr></thead><tbody>' + ''.join(ret_rows) + '</tbody></table></div><p class="muted"><small>Rows are listed in past-keep-until.csv. PrivacyHawk deletes nothing.</small></p>') if ret_rows else '<p class="muted">No keep-until rules set. Add [[retention]] rules to privacyhawk.toml.</p>'}
<h2>What the laws in this scan say about keeping data</h2><ul>{pack_notes}</ul>
{('<h2>Could not scan</h2><ul>' + errors + '</ul>') if errors else ''}{('<h2>Left out</h2><ul>' + left_out + '</ul>') if left_out else ''}
<footer>Offline scan by PrivacyHawk {_e(r.version)}. Nothing was sent anywhere, and every value shown is masked.
Sampled the first {r.sample_rows:,} rows of each table. "Right / Not right" marks are kept in this browser only.
This map supports your compliance work; it is not legal advice.</footer></main>"""
    return _page("PrivacyHawk data map", body, _JS)


def render_summary(r: ScanResult) -> str:
    """One page for leaders: risk, what it means, top five suggested fixes, the DPDP timeline. Print to PDF."""
    s = summary(r)
    score, working = risk(r)
    level = "red" if score >= 60 else "amber" if score >= 25 else "green"
    fixes = "".join(f'<tr><td><b>{i}</b></td><td>{_e(x["what"])}<br><small class="muted">{x["columns"]} column(s)</small></td>'
                    f'<td>{_e(x["fix"])}<br><small class="muted">{_e(x["why"])}</small></td></tr>'
                    for i, x in enumerate(top_fixes(r), 1))
    body = f"""{_top(r, "Leader summary")}<main class="wrap" style="max-width:860px">
<div class="hero"><div class="kicker">One-page summary · {_e(dt.date.fromisoformat(r.as_of).strftime('%d %b %Y'))}</div>
<h1>Personal data risk: {'High' if level == 'red' else 'Medium' if level == 'amber' else 'Low'}</h1>
<p class="tagline">{_e(deadline(dt.date.fromisoformat(r.as_of)))}</p></div>
<div class="kpis"><div class="kpi {level}"><b>{score}</b><span>risk score (0-100)</span></div>
<div class="kpi"><b>{s['columns_with_personal_data']:,}</b><span>columns with personal data</span></div>
<div class="kpi {'red' if s['high_sensitivity_columns'] else ''}"><b>{s['high_sensitivity_columns']:,}</b><span>high-sensitivity</span></div>
<div class="kpi {'amber' if s['rows_past_keep_until'] else ''}"><b>{s['rows_past_keep_until']:,}</b><span>rows past keep-until</span></div></div>
<h2>What this means</h2><div class="glance">{_glance_html(r)}</div>
<h2>Top five suggested fixes</h2><div class="tablewrap"><table class="compact"><thead><tr><th>#</th><th>Data</th><th>Suggested fix and reason</th></tr></thead>
<tbody>{fixes or '<tr><td colspan="3">Nothing to fix in what was scanned.</td></tr>'}</tbody></table></div>
<p class="muted"><small>Suggestions only: nothing is changed unless your team chooses to. Score working: {_e("; ".join(working) or "nothing found")}.
Guidance to support your compliance work, not legal advice. Full detail: <a href="report.html">report.html</a>.
To make a PDF, print this page.</small></p></main>"""
    return _page("PrivacyHawk leader summary", body)


class HtmlWriter:
    name = "html"

    def write(self, result: ScanResult, out_dir: Path) -> Path:
        p = Path(out_dir) / "report.html"
        p.write_text(render_html(result), encoding="utf-8")
        (Path(out_dir) / "summary.html").write_text(render_summary(result), encoding="utf-8")
        return p

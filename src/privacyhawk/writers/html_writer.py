"""HTML report writer. Depends only on the shared model."""
from __future__ import annotations

import html
from pathlib import Path

from ..model import HEADLINE, ScanResult, summary


def _e(x) -> str:
    return html.escape(str(x), quote=True)


_CSS = """
body{font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#f6f7f9;color:#1b1f24}
header{background:#102a43;color:#fff;padding:20px 28px}header h1{margin:0;font-size:22px}
header p{margin:4px 0 0;color:#bcccdc}header .tag{color:#f0b429;margin:0 0 10px;font-size:14px}header .tag span{color:#d9e2ec;font-weight:400}main{padding:20px 28px;max-width:1200px}
.cards{display:flex;gap:12px;flex-wrap:wrap;margin:8px 0 20px}
.card{background:#fff;border:1px solid #d9e2ec;border-radius:10px;padding:12px 16px;min-width:150px}
.card b{display:block;font-size:24px}.card span{color:#52606d;font-size:13px}
table{border-collapse:collapse;width:100%;background:#fff;border:1px solid #d9e2ec;border-radius:8px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid #eef2f6;vertical-align:top;font-size:14px}
th{background:#f0f4f8;font-weight:600}code{font-size:13px}
.pill{display:inline-block;border-radius:999px;padding:1px 9px;font-size:12px;font-weight:600}
.high{background:#ffe3e3;color:#a61b1b}.medium{background:#fff3c4;color:#8d6100}.low{background:#e3f8ff;color:#035388}
.Local{background:#e6f6ec;color:#1d6b3a}.Global{background:#e8eaff;color:#3a3f9e}.Both{background:#f3e8ff;color:#6b2a9e}
.Custom{background:#eee;color:#444}
.switch{display:inline-flex;border:1px solid #9fb3c8;border-radius:8px;overflow:hidden;margin:6px 0 12px}
.switch button{border:0;background:#fff;padding:6px 14px;cursor:pointer;font-size:14px}
.switch button.on{background:#102a43;color:#fff}.notes{color:#52606d;font-size:13px}
h2{margin:26px 0 8px;font-size:18px}.muted{color:#52606d}
"""

_JS = """
document.querySelectorAll('.switch button').forEach(b=>b.addEventListener('click',()=>{
 document.querySelectorAll('.switch button').forEach(x=>x.classList.remove('on'));b.classList.add('on');
 const v=b.dataset.v;document.querySelectorAll('tr[data-scope]').forEach(r=>{
  r.style.display=(v==='all'||r.dataset.scope===v)?'':'none';});}));
"""


def render_html(r: ScanResult) -> str:
    s = summary(r)
    packs = r.packs
    region = r.region.capitalize()
    pack_txt = ", ".join(f"{p.id.upper()} ({p.law})" for p in packs)
    lines = list(dict.fromkeys(p.tagline for p in packs if p.tagline))
    taglines = "".join(f"<br><span>{_e(t)}</span>" for t in lines)
    rows = []
    for f in r.findings:
        rows.append(
            f'<tr data-scope="{_e(f.scope)}"><td><code>{_e(f.table)}</code></td><td><code>{_e(f.column)}</code></td>'
            f'<td>{_e(f.label)}</td><td><span class="pill {_e(f.sensitivity)}">{_e(f.sensitivity)}</span></td>'
            f'<td><span class="pill {_e(f.scope)}">{_e(f.scope)}</span> <span class="muted">{_e(" ".join(f.laws))}</span></td>'
            f'<td>{_e(f.evidence)}' + (f'<br><span class="muted">{f.hits} of {f.checked} values</span>' if f.hits else "")
            + f'</td><td><code>{_e(" | ".join(f.examples))}</code></td><td class="notes">{_e(" ".join(f.notes))}</td></tr>')
    ret_rows = []
    for x in r.retention:
        ret_rows.append(
            f"<tr><td><code>{_e(x.table)}</code></td><td><code>{_e(x.date_column)}</code></td><td>{x.keep_days} days"
            f"</td><td>{_e(x.cutoff)}</td><td><b>{x.past_due:,}</b> of {x.rows_checked:,}</td>"
            f"<td class='notes'>{_e(x.error or x.why)}"
            + (f" {x.unreadable_dates} dates could not be read." if x.unreadable_dates else "") + "</td></tr>")
    pack_notes = "".join(f"<li><b>{_e(p.id.upper())}</b> ({_e(p.law)}): {_e(p.retention_note)} "
                         f"<span class='muted'>{_e(p.sensitive_note)}</span></li>" for p in packs)
    errors = "".join(f"<li>{_e(e)}</li>" for e in r.errors)
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>PrivacyHawk data map</title><style>{_CSS}</style></head><body>
<header><p class="tag"><b>{_e(HEADLINE)}</b>{taglines}</p><h1>PrivacyHawk data map</h1><p>Switch: <b>{_e(region)}</b> · {_e(pack_txt)} · as of {_e(r.as_of)}</p></header>
<main>
<div class="cards">
<div class="card"><b>{s['tables_scanned']}</b><span>tables scanned</span></div>
<div class="card"><b>{s['columns_with_personal_data']}</b><span>columns with personal data</span></div>
<div class="card"><b>{s['high_sensitivity_columns']}</b><span>high-sensitivity columns</span></div>
<div class="card"><b>{s['rows_past_keep_until']:,}</b><span>rows past keep-until date</span></div>
<div class="card"><b>{s['columns_with_children']}</b><span>columns with children's data</span></div>
</div>
<h2>Where personal data lives</h2>
<div class="switch"><button class="on" data-v="all">All</button><button data-v="Local">Local</button>
<button data-v="Global">Global</button><button data-v="Both">Both</button></div>
<table><thead><tr><th>Table</th><th>Column</th><th>What</th><th>Sensitivity</th><th>Scope · laws</th>
<th>Found by</th><th>Masked examples</th><th>Notes</th></tr></thead><tbody>
{''.join(rows) or '<tr><td colspan="8">No personal data found.</td></tr>'}</tbody></table>
<h2>Keep-until checks</h2>
{('<table><thead><tr><th>Table</th><th>Date column</th><th>Keep for</th><th>Cutoff</th><th>Rows past it</th><th>Notes</th></tr></thead><tbody>' + ''.join(ret_rows) + '</tbody></table><p class="muted">Rows are listed in past-keep-until.csv. PrivacyHawk deletes nothing.</p>') if ret_rows else '<p class="muted">No keep-until rules set. Add [[retention]] rules to privacyhawk.toml.</p>'}
<h2>What the laws in this scan say about keeping data</h2><ul>{pack_notes}</ul>
{('<h2>Could not scan</h2><ul>' + errors + '</ul>') if errors else ''}
<p class="muted">Offline scan by PrivacyHawk {_e(r.version)}. Nothing was sent anywhere, and every value shown is masked.
Sampled the first {r.sample_rows:,} rows of each table. This map supports your compliance work; it is not legal advice.</p>
</main><script>{_JS}</script></body></html>"""


class HtmlWriter:
    name = "html"

    def write(self, result: ScanResult, out_dir: Path) -> Path:
        p = Path(out_dir) / "report.html"
        p.write_text(render_html(result), encoding="utf-8")
        return p

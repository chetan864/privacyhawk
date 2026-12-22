"""Builds the PrivacyHawk website pages from the docs and the theme: home, guided demo, guides, legal drafts.
Run: python tools/make_site.py OUT_DIR"""
import html
import re
import shutil
import sys
from pathlib import Path

import markdown

from privacyhawk.theme import CSS, LOGO

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
CONTACT = "mailto:chetan.vs9202@gmail.com?subject=PrivacyHawk%20pilot"
GH = "https://github.com/chetan864/privacyhawk"

SITE_CSS = """
.nav a{color:var(--text-2);font-size:13.5px;margin-left:18px}.nav a:hover{color:var(--text);text-decoration:none}
.hero-big{padding:72px 0 40px;text-align:center}.hero-big h1{font-size:48px;line-height:1.08;letter-spacing:-.035em;max-width:900px;margin:12px auto 16px}
.hero-big p{font-size:17px;color:var(--text-2);max-width:720px;margin:0 auto 10px}
.grad{background:linear-gradient(90deg,var(--accent),#b05bd6);-webkit-background-clip:text;background-clip:text;color:transparent}
.cta{display:flex;gap:10px;justify-content:center;margin-top:26px;flex-wrap:wrap}
.kicker{color:var(--accent);font-weight:600;font-size:12px;letter-spacing:.06em;text-transform:uppercase}
.code{white-space:pre;font:13px/1.6 var(--mono);background:#0b0c0f;color:#e6e6ef;border-radius:var(--r);padding:16px 18px;overflow:auto;border:1px solid #22262f;text-align:left}
.code .c{color:#7f8596}.code .p{color:#8b8bf5}
.features{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:28px 0}@media(max-width:860px){.features{grid-template-columns:1fr}.hero-big h1{font-size:34px}}
.feature{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);padding:18px;box-shadow:var(--shadow);transition:transform .15s,box-shadow .15s}
.feature:hover{transform:translateY(-2px);box-shadow:var(--shadow-lg)}.feature b{display:block;margin-bottom:6px;font-size:15px}.feature p{color:var(--text-3);margin:0;font-size:13.5px}
.feature .ic{width:30px;height:30px;border-radius:9px;background:var(--accent-soft);color:var(--accent);display:grid;place-items:center;margin-bottom:12px;font-size:15px}
.band{background:var(--panel);border-top:1px solid var(--line);border-bottom:1px solid var(--line);padding:8px 0;margin:36px 0}
.plans{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}@media(max-width:860px){.plans{grid-template-columns:1fr}}
.plan{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);padding:22px;box-shadow:var(--shadow)}
.plan.hot{border-color:var(--accent);box-shadow:0 0 0 4px var(--accent-soft)}.plan h3{margin:0;color:var(--text);font-size:17px}
.plan ul{padding-left:18px;color:var(--text-2);font-size:13.5px}.plan{display:flex;flex-direction:column}.plan .buyrow{margin-top:auto;padding-top:12px;display:flex;gap:8px;flex-wrap:wrap}.plan .buyrow .btn{flex:1;text-align:center;justify-content:center}.plan .buy[disabled]{opacity:.55;cursor:default}.plan .price{font-size:13px;color:var(--text-3);margin:6px 0 10px}
.doc{max-width:820px}.doc h1{font-size:32px;margin-top:20px}.doc h2{border-top:1px solid var(--line);padding-top:24px}
.doc pre{font:13px/1.6 var(--mono);background:#0b0c0f;color:#e6e6ef;border-radius:var(--r);padding:14px 16px;overflow:auto}
.doc pre code{background:none;border:0;color:inherit;padding:0}.doc table{margin:10px 0 16px}.doc td,.doc th{font-size:13.5px}
.doc blockquote{border-left:3px solid var(--accent);margin:0;padding:4px 14px;color:var(--text-2)}
.side{display:grid;grid-template-columns:220px 1fr;gap:40px}@media(max-width:860px){.side{grid-template-columns:1fr}.toc{display:none}}
.toc a{display:block;color:var(--text-2);font-size:13.5px;padding:5px 0}.toc a.on{color:var(--accent);font-weight:600}
.draft{background:var(--amber-soft);color:var(--amber);border-radius:var(--r-sm);padding:10px 14px;font-weight:600;font-size:13.5px;margin:8px 0 18px}
/* guided demo */
.demo{display:grid;grid-template-columns:300px 1fr;gap:0;background:var(--panel);border:1px solid var(--line);border-radius:16px;overflow:hidden;box-shadow:var(--shadow-lg)}
@media(max-width:860px){.demo{grid-template-columns:1fr}}
.demo-steps{border-right:1px solid var(--line);padding:18px;background:var(--panel-2)}.demo-steps button{display:block;width:100%;text-align:left;border:0;background:none;
 color:var(--text-3);padding:10px 12px;border-radius:9px;cursor:pointer;font:500 13.5px var(--sans);margin-bottom:2px;transition:all .15s}
.demo-steps button.on{background:var(--panel);color:var(--text);box-shadow:var(--shadow)}.demo-steps button span{display:block;font-size:12px;color:var(--text-3);font-weight:400}
.screen{padding:26px 28px;min-height:420px;position:relative}.frame{animation:fade .35s ease}@keyframes fade{from{opacity:0;transform:translateY(6px)}to{opacity:1}}
.bar2{height:4px;background:var(--line);border-radius:4px;overflow:hidden;margin-top:18px}.bar2 i{display:block;height:100%;width:0;background:var(--accent);transition:width .2s linear}
.term{font:12.5px/1.7 var(--mono);background:#0b0c0f;color:#d9dbe8;border-radius:12px;padding:14px 16px}.term .ok{color:#4cc38a}.term .dim{color:#7f8596}
.mini td{font-size:12.5px;padding:8px 10px}.ctl{display:flex;gap:8px;margin-top:16px;align-items:center}
"""


BASE = "/privacyhawk/"


def page(title, body, active="", desc=""):
    nav = "".join(f'<a href="{h}"{" style=\'color:var(--text)\'" if active == k else ""}>{t}</a>' for k, t, h in (
        ("demo", "Demo", BASE + "demo.html"), ("guides", "Guides", BASE + "docs/walkthrough.html"),
        ("plans", "Plans", BASE + "#plans"), ("gh", "GitHub", GH)))
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark"><title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc or 'PrivacyHawk finds personal data across your databases, warehouses and cloud storage, offline, and suggests a fix for each finding.')}">
<style>{CSS}{SITE_CSS}</style></head><body>
<div class="top"><div class="wrap"><a class="brand" href="{BASE}" style="color:var(--text)">{LOGO}PrivacyHawk</a>
<div class="spacer"></div><nav class="nav">{nav}</nav></div></div>
{body}
<footer class="wrap" style="padding-bottom:40px">PrivacyHawk runs on your machine and stores no customer data. Suggests, never enforces; you stay in control.
Guidance to support your compliance work, not legal advice. ·
<a href="{BASE}docs/legal/README.html">Terms, privacy and DPA (drafts for lawyer review)</a> ·
<a href="{CONTACT}">Contact</a></footer></body></html>"""


HOME = f"""<main><div class="wrap">
<section class="hero-big"><div class="kicker">DPDP · GDPR · offline</div>
<h1>The elephant in your database: <span class="grad">personal data nobody has mapped.</span></h1>
<p>PrivacyHawk finds it before the regulator does: across databases, warehouses, NoSQL, cloud storage and files,
law by law, with a suggested fix for every finding.</p>
<div id="tag" class="muted"></div>
<div class="cta"><a class="btn primary" href="#video">Watch the 30-second demo</a><a class="btn" href="{BASE}docs/walkthrough.html">Read the walkthrough</a>
<a class="btn" href="{CONTACT}">Ask for a pilot</a></div></section>
<div class="seg" style="display:flex;justify-content:center;width:max-content;margin:0 auto" id="sw">
<button data-v="local">Local · India</button><button data-v="global">Global</button><button class="on" data-v="both">Both</button></div>
<div style="max-width:760px;margin:16px auto 0"><div class="code"><span class="c"># install and try it on made-up data</span>
<span class="p">$</span> pip install privacyhawk
<span class="p">$</span> privacyhawk demo
<span class="p">$</span> privacyhawk app            <span class="c"># or click through it in your browser</span></div></div>

<div class="features">
<div class="feature"><div class="ic">◎</div><b>Finds it by value, not guesswork</b><p>Aadhaar passes Verhoeff, cards Luhn, IBAN mod-97, GSTIN, NHS and NRIC their check digits. Inside free text and nested JSON too.</p></div>
<div class="feature"><div class="ic">✚</div><b>Health data too</b><p>ABHA numbers and addresses, US NPI, ICD-10 diagnosis codes and health words in notes, mapped to HIPAA, GDPR and DPDP in Enterprise.</p></div>
<div class="feature"><div class="ic">⇄</div><b>Follows where it travels</b><p>Pro: the same PAN in four systems, and how it got there, from dbt, Airflow/OpenLineage, Unity Catalog, Snowflake and BigQuery history.</p></div>
<div class="feature"><div class="ic">✓</div><b>Suggests the fix</b><p>Mask, tokenise, erase or restrict, with the DPDP or GDPR reason and a script to review. Applied only if you choose to.</p></div>
<div class="feature"><div class="ic">◐</div><b>Plain English on top</b><p>A red, amber and green summary, a risk score that shows its working, and one page for the board.</p></div>
<div class="feature"><div class="ic">⌂</div><b>Your data stays with you</b><p>Runs on your machine, reads only, masks every value. No telemetry, no cloud, no licence calls home.</p></div>
<div class="feature"><div class="ic">▦</div><b>26 sources</b><p>Postgres, MySQL, SQL Server, Oracle, Redshift, MongoDB, DynamoDB, S3, Azure, GCS and more. Snowflake, BigQuery, Databricks, Fabric and Firestore are in beta.</p></div>
</div></div>

<div class="wrap" id="video"><h2>See it in 45 seconds</h2>
<p class="muted">One scan, from source to fix. Made-up data, masked values.</p>
<video controls playsinline preload="metadata" poster="{BASE}media/privacyhawk-demo-poster.png" style="width:100%;max-width:960px;display:block;margin:16px auto 0;border-radius:16px;border:1px solid var(--line);box-shadow:0 12px 40px rgba(22,24,29,.10)"><source src="{BASE}media/privacyhawk-demo.mp4" type="video/mp4">Your browser can't play this video. <a href="{BASE}demo.html">Open the guided demo</a>.</video>
<p style="text-align:center;margin-top:10px"><a href="{BASE}demo.html">Prefer to click through? Open the guided demo</a></p></div>

<div class="band"><div class="wrap"><h2 style="margin-top:12px">What a scan shows</h2>
<p class="muted">A masked sample from made-up data. Use the switch above to see Local, Global or Both.</p>
<div class="tablewrap"><table><thead><tr><th>Where</th><th>What</th><th>Scope</th><th>Masked</th><th>Suggested fix</th></tr></thead><tbody id="rows"></tbody></table></div>
<p style="margin-top:14px"><a href="{BASE}sample-report.html">Open the full sample report</a> · <a href="{BASE}sample-summary.html">the one-page leader summary</a></p></div></div>

<div class="wrap" id="plans"><h2>Plans</h2><p class="muted">Each plan is its own plug-in on the same core, switched on by an offline key. Prices in US dollars, exclusive of tax; tax is added at checkout. No free trial: the Free plan is the way to try it.</p>
<div class="plans">
<div class="plan"><h3>Free</h3><div class="price"><b style="font-size:26px;color:var(--text)">$0</b> · open source, Apache-2.0</div><ul><li>All 26 sources</li><li>Local / Global / Both</li><li>Masked data map, summary, leader page</li><li>Suggested fix and script per finding</li><li>Guided app and feedback</li></ul><div class="buyrow"><a class="btn" href="{BASE}docs/walkthrough.html">Install free</a></div></div>
<div class="plan hot"><h3>Pro</h3><div class="price"><b style="font-size:26px;color:var(--text)">$399</b> a month, or $3,990 a year (two months free)</div><ul><li>Source tracking: value matching and lineage</li><li>Tamper-evident audit log, scan diffs</li><li>Triage dashboard with "do this next"</li><li>Slack alerts (off by default)</li><li>Data requests, breach impact, consent check, data-outside-India flag</li></ul><div class="buyrow"><button class="btn primary buy" type="button" data-plan="pro_monthly" disabled>Buy monthly</button><button class="btn buy" type="button" data-plan="pro_yearly" disabled>Buy yearly</button></div></div>
<div class="plan"><h3>Enterprise</h3><div class="price"><b style="font-size:26px;color:var(--text)">From $15,000</b> a year · 60-day pilot $2,500</div><ul><li>Everything in Pro</li><li>Regulator mapping: India (RBI, SEBI, IRDAI), EU (GDPR, DORA), US (CCPA, GLBA, HIPAA), UK (FCA), Singapore (MAS), PCI DSS</li><li>One-click fixes, opt-in: preview, approver, backup, undo</li><li>Evidence pack for auditors</li><li>Policy packs, teams and owners</li></ul><div class="buyrow"><button class="btn primary buy" type="button" data-plan="enterprise" disabled>Buy Enterprise</button><button class="btn buy" type="button" data-plan="pilot" disabled>Buy the pilot</button></div></div>
</div><p class="muted" style="margin-top:16px">Pay by card through Paddle's secure checkout; Paddle adds any VAT, GST or sales tax for your country and shows the total before you pay. Your licence key arrives by email. Prefer an invoice or a purchase order? <a href="{CONTACT}">Email us</a>.</p></div></main>
<script>
const TAG={{local:"DPDP fines go up to ₹250 crore, and most firms don't know where their personal data lives.",
global:"GDPR fines go up to €20 million or 4% of worldwide yearly revenue, whichever is higher, and most firms can't say where their personal data lives."}};
const ROWS=[["customers.csv · aadhaar_no","Aadhaar number","Local","XXXX XXXX 0124","Replace with a token; show at most the last 4"],
["kyc_documents · pan","PAN","Local","XXXXXXXX4F","Mask to the last 4; restrict the full value"],
["customers.csv · upi_id","UPI ID","Local","r***@okaxis","Mask the handle in screens and exports"],
["intl_customers · ssn","US Social Security number","Global","XXX-XX-5750","Replace with a token; keep the last 4 at most"],
["intl_customers · iban","IBAN","Global","XXXX…8441","Encrypt at rest; mask to the last 4"],
["intl_customers · nhs_number","UK NHS number","Global","XXX XXX X991","Encrypt; restrict to care teams"],
["payments · card_number","Payment card number","Both","XXXX XXXX XXXX 4242","Use your payment provider's token"],
["customers.csv · email","Email address","Both","a***@example.in","Restrict access; mask in exports"]];
function show(v){{document.getElementById('tag').innerHTML=(v==='both'?[TAG.local,TAG.global]:[TAG[v]]).map(t=>'<div>'+t+'</div>').join('');
document.getElementById('rows').innerHTML=ROWS.filter(r=>v==='both'||r[2]===(v==='local'?'Local':'Global')||r[2]==='Both').map(r=>
'<tr><td><code>'+r[0]+'</code></td><td>'+r[1]+'</td><td><span class="pill '+r[2]+'">'+r[2]+'</span></td><td><code>'+r[3]+'</code></td><td>'+r[4]+'</td></tr>').join('');}}
document.querySelectorAll('#sw button').forEach(b=>b.onclick=()=>{{document.querySelectorAll('#sw button').forEach(x=>x.classList.remove('on'));b.classList.add('on');show(b.dataset.v);}});show('both');
</script>
<script>
// Paddle checkout, same setup as the other Hawk sites. Client token and price ids are public by design.
const PADDLE={{environment:"production",clientToken:"live_3f684c9b0d9857a687e3baec10d",
prices:{{pro_monthly:"pri_01maeagyvnerdbxm4rpfknvbff",pro_yearly:"pri_01maeaj53pt2jjtr7y3pr568b3",enterprise:"pri_01maeakvg68kyaas2tjc2xewg3",pilot:"pri_01maeanq6aypabcqegdzef7zz0"}}}};
(function(){{const bs=document.querySelectorAll(".plan .buy");if(!PADDLE.clientToken||!Object.values(PADDLE.prices).every(Boolean))return;
const s=document.createElement("script");s.src="https://cdn.paddle.com/paddle/v2/paddle.js";
s.onload=()=>{{if(PADDLE.environment==="sandbox")Paddle.Environment.set("sandbox");Paddle.Initialize({{token:PADDLE.clientToken}});
bs.forEach(b=>{{const id=PADDLE.prices[b.dataset.plan];if(!id)return;b.disabled=false;b.addEventListener("click",()=>Paddle.Checkout.open({{items:[{{priceId:id,quantity:1}}]}}));}});
const want=new URLSearchParams(location.search).get("buy");if(want&&Object.prototype.hasOwnProperty.call(PADDLE.prices,want))Paddle.Checkout.open({{items:[{{priceId:PADDLE.prices[want],quantity:1}}]}});}};
document.head.append(s);}})();
</script>"""

DEMO = """<main class="wrap"><div class="hero"><div class="kicker">30-second guided demo</div><h1>One scan, from source to fix</h1>
<p class="tagline">Made-up data, masked values. Plays by itself; click a step to jump.</p></div>
<div class="demo"><div class="demo-steps" id="steps"></div><div class="screen"><div id="frame" class="frame"></div><div class="bar2"><i id="prog"></i></div>
<div class="ctl"><button class="btn" id="pp">Pause</button><button class="btn" id="nx">Next</button><span class="muted" id="cnt"></span></div></div></div>
<p class="muted" style="margin-top:14px">Try it yourself: <code>pip install privacyhawk</code> then <code>privacyhawk app</code>.</p></main>
<script>
const S=[
["Connect a source","Read-only, on your machine",`<h2 style="margin-top:0">Where is your personal data?</h2><p class="muted">PrivacyHawk connects read-only. Passwords never appear in a report.</p>
<div class="term"><span class="dim">$</span> privacyhawk scan ./exports postgresql://reader@db.internal/crm s3://acme-exports/<br><span class="ok">✓</span> ./exports: 4 files<br><span class="ok">✓</span> postgresql://db.internal/crm: 3 tables<br><span class="ok">✓</span> s3://acme-exports/: 12 files sampled</div>`],
["Pick the laws","Local, Global or Both",`<h2 style="margin-top:0">Which laws?</h2><div class="cards3" style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px">
<div class="card"><b>Local</b><p class="muted">India · DPDP: Aadhaar, PAN, UPI, mobile</p></div><div class="card"><b>Global</b><p class="muted">GDPR, US, UK, Singapore</p></div>
<div class="card" style="border-color:var(--accent);box-shadow:0 0 0 4px var(--accent-soft)"><b>Both</b><p class="muted">Everything, for firms with customers everywhere</p></div></div>`],
["Scan","Checks, not guesses",`<h2 style="margin-top:0">Scanning</h2><div class="term">Reading a sample of each table…<br>Aadhaar: Verhoeff check passes on <span class="ok">300 of 300</span><br>account_no: 12-digit but only 9% pass → <span class="dim">not Aadhaar</span><br>support notes: Aadhaar inside free text in <span class="ok">51 rows</span><br>dob: <span class="ok">14 children</span> under 18</div>`],
["See it at a glance","Red, amber, green",`<div class="kpis" style="margin-top:0"><div class="kpi red"><b>89</b><span>risk score</span></div><div class="kpi"><b>34</b><span>columns with personal data</span></div><div class="kpi amber"><b>149</b><span>rows past keep-until</span></div></div>
<div class="glance"><div class="rag red"><span class="dot"></span><div><b>Aadhaar, PAN and IBAN sit in full in 12 columns across 4 systems</b><p>Masking or tokenising these cuts risk fastest.</p></div></div>
<div class="rag red"><span class="dot"></span><div><b>Children's birth dates in 1 column</b><p>DPDP s.9 needs a parent's verifiable consent.</p></div></div></div>`],
["Follow where it travels","Pro: source tracking",`<h2 style="margin-top:0">PAN appears in 4 systems</h2><svg viewBox="0 0 640 170" width="100%"><defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0L10,5L0,10z" fill="#486581"/></marker></defs>
<g font-family="ui-monospace,monospace" font-size="12"><rect x="10" y="20" width="170" height="40" rx="8" fill="var(--panel)" stroke="var(--red)"/><text x="22" y="45" fill="var(--text)">crm.customers.pan</text>
<rect x="240" y="20" width="170" height="40" rx="8" fill="var(--panel)" stroke="var(--red)"/><text x="252" y="45" fill="var(--text)">marts.dim_customer</text>
<rect x="470" y="20" width="160" height="40" rx="8" fill="var(--panel)" stroke="var(--red)"/><text x="482" y="45" fill="var(--text)">marketing_list.csv</text>
<rect x="240" y="110" width="170" height="40" rx="8" fill="var(--panel)" stroke="var(--red)"/><text x="252" y="135" fill="var(--text)">core.kyc_documents</text></g>
<path d="M180,40L238,40" stroke="#486581" stroke-width="1.6" marker-end="url(#a)"/><path d="M410,40L468,40" stroke="#486581" stroke-width="1.6" marker-end="url(#a)"/>
<path d="M95,60L325,110" stroke="#c65d21" stroke-width="1.4" stroke-dasharray="5 4"/>
<text x="186" y="32" font-size="11" fill="var(--text-3)">dbt</text><text x="414" y="32" font-size="11" fill="var(--text-3)">Airflow</text><text x="150" y="100" font-size="11" fill="var(--text-3)">same people: 200</text></svg>
<p class="muted">Solid: lineage records. Dashed: same values, matched as salted hashes in memory.</p>`],
["Fix it, your way","Suggested, never forced",`<h2 style="margin-top:0">Do this next</h2><div class="next"><div><div class="label">Suggested</div><h3>Mask PAN to the last 4 wherever the full number isn't needed</h3>
<p class="muted" style="margin:0">DPDP s.8(5) and Rules r.6 name masking and tokens as safeguards.</p></div></div>
<div class="term" style="margin-top:12px"><span class="dim">-- fix-scripts/001_dim_customer_pan.sql (review, then run it yourself)</span><br>CREATE TABLE dim_customer_backup AS SELECT * FROM dim_customer;<br>UPDATE dim_customer SET pan = 'XXXXXX' || RIGHT(pan, 4);</div>
<p class="muted">Enterprise can apply it for you, only if you opt in: preview, named approver, backup, undo, audit entry.</p>`]];
let i=0,t=0,run=true;const D=5000;const steps=document.getElementById('steps');
S.forEach((s,k)=>{const b=document.createElement('button');b.innerHTML=s[0]+'<span>'+s[1]+'</span>';b.onclick=()=>{i=k;t=0;draw();};steps.appendChild(b);});
function draw(){document.querySelectorAll('#steps button').forEach((b,k)=>b.classList.toggle('on',k===i));const f=document.getElementById('frame');
 f.classList.remove('frame');void f.offsetWidth;f.classList.add('frame');f.innerHTML=S[i][2];document.getElementById('cnt').textContent=(i+1)+' of '+S.length;}
document.getElementById('pp').onclick=e=>{run=!run;e.target.textContent=run?'Pause':'Play';};
document.getElementById('nx').onclick=()=>{i=(i+1)%S.length;t=0;draw();};
setInterval(()=>{if(!run)return;t+=100;document.getElementById('prog').style.width=(t/D*100)+'%';if(t>=D){t=0;i=(i+1)%S.length;draw();}},100);draw();
</script>"""


def md_page(src: Path, rel: str, toc: list) -> str:
    text = src.read_text(encoding="utf-8")
    text = re.sub(r"\]\(([^)#:]+)\.md(#[^)]*)?\)", lambda m: f"]({m.group(1)}.html{m.group(2) or ''})", text)
    text = text.replace("](sample-report/report.html)", f"]({BASE}sample-report.html)")
    body = markdown.markdown(text, extensions=["tables", "fenced_code"])
    draft = '<div class="draft">DRAFT – for lawyer review, not legal advice.</div>' if "/legal/" in rel else ""
    links = "".join(f'<a href="{BASE}{h}" class="{"on" if h == rel else ""}">{t}</a>' for t, h in toc)
    title = re.search(r"^# (.+)$", text, re.M)
    return page(f"{title.group(1) if title else 'PrivacyHawk'} · PrivacyHawk",
                f'<main class="wrap side"><aside class="toc">{links}</aside><article class="doc">{draft}{body}</article></main>',
                "guides")


def build(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page("PrivacyHawk: find personal data before the regulator does", HOME), encoding="utf-8")
    (out / "demo.html").write_text(page("PrivacyHawk 30-second demo", DEMO, "demo"), encoding="utf-8")
    sample = DOCS / "sample-report"
    shutil.copy(sample / "report.html", out / "sample-report.html")
    shutil.copy(sample / "summary.html", out / "sample-summary.html")
    toc = [("Walkthrough", "docs/walkthrough.html"), ("Runbooks", "docs/runbooks/index.html"),
           ("Troubleshooting", "docs/troubleshooting.html"), ("Fix guide", "docs/fixes.html"), ("Plans", "docs/plans.html"), ("Big data", "docs/big-data.html"),
           ("Legal drafts", "docs/legal/README.html")]
    for src in sorted(DOCS.rglob("*.md")):
        rel = "docs/" + str(src.relative_to(DOCS)).replace(".md", ".html")
        dst = out / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(md_page(src, rel, toc), encoding="utf-8")
    print(f"site written to {out}")


if __name__ == "__main__":
    build(Path(sys.argv[1]))

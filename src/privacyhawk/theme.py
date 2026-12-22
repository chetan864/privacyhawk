"""PrivacyHawk's design system, shared by the report, the leader summary, the local app and plug-ins.
One type scale, one spacing scale, a quiet neutral palette with one accent, light and dark modes."""

CSS = r"""
:root{
  --bg:#fbfbfc;--panel:#ffffff;--panel-2:#f5f6f8;--line:#e7e8ec;--line-2:#d9dbe1;
  --text:#16181d;--text-2:#4a4f5c;--text-3:#7a8090;
  --accent:#5b5bd6;--accent-2:#4646c2;--accent-soft:#eeeefc;
  --red:#d93036;--red-soft:#fdecec;--amber:#b25e09;--amber-soft:#fdf3e4;--green:#1a7f4b;--green-soft:#e7f6ee;
  --blue:#0b6bcb;--blue-soft:#e8f1fc;
  --r:12px;--r-sm:8px;--shadow:0 1px 2px rgba(16,24,40,.04),0 1px 3px rgba(16,24,40,.06);
  --shadow-lg:0 12px 32px -8px rgba(16,24,40,.14),0 4px 8px -4px rgba(16,24,40,.06);
  --mono:ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,monospace;
  --sans:Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
}
@media (prefers-color-scheme:dark){:root{
  --bg:#0b0c0f;--panel:#121419;--panel-2:#171a21;--line:#22262f;--line-2:#2d323d;
  --text:#ecedf0;--text-2:#b4b8c3;--text-3:#808696;
  --accent:#8b8bf5;--accent-2:#a5a5ff;--accent-soft:#1d1d3a;
  --red:#ff6b6b;--red-soft:#2a1416;--amber:#f5b041;--amber-soft:#2a2010;--green:#4cc38a;--green-soft:#0f2419;
  --blue:#6cb2ff;--blue-soft:#0f1d2e;--shadow:0 1px 2px rgba(0,0,0,.4);--shadow-lg:0 12px 32px -8px rgba(0,0,0,.6);
}}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--text);font:14px/1.55 var(--sans);-webkit-font-smoothing:antialiased;
  font-feature-settings:"cv11","ss01"}
a{color:var(--accent);text-decoration:none}a:hover{color:var(--accent-2);text-decoration:underline}
code{font:12.5px/1.4 var(--mono);color:var(--text-2);background:var(--panel-2);border:1px solid var(--line);
  border-radius:6px;padding:1px 6px;word-break:break-all}
h1{font-size:28px;line-height:1.2;letter-spacing:-.02em;margin:0 0 6px;font-weight:650}
h2{font-size:18px;letter-spacing:-.01em;margin:40px 0 12px;font-weight:620}
h3{font-size:14px;margin:24px 0 8px;font-weight:600;color:var(--text-2)}
p{margin:0 0 12px}.muted{color:var(--text-3)}small{font-size:12px}
.wrap{max-width:1180px;margin:0 auto;padding:32px 28px 80px}
.top{position:sticky;top:0;z-index:5;backdrop-filter:saturate(180%) blur(12px);background:color-mix(in srgb,var(--bg) 82%,transparent);
  border-bottom:1px solid var(--line)}
.top .wrap{display:flex;align-items:center;gap:14px;padding-top:12px;padding-bottom:12px}
.brand{display:flex;align-items:center;gap:10px;font-weight:650;letter-spacing:-.01em}
.logo{width:26px;height:26px;border-radius:8px;background:linear-gradient(135deg,var(--accent),#8e5bd6);
  display:grid;place-items:center;color:#fff;font-size:13px;box-shadow:var(--shadow)}
.spacer{flex:1}.chip{font-size:12px;color:var(--text-2);background:var(--panel);border:1px solid var(--line);
  border-radius:999px;padding:3px 10px}
.hero{padding:28px 0 8px}.hero .kicker{color:var(--accent);font-weight:600;font-size:12px;letter-spacing:.06em;text-transform:uppercase}
.tagline{color:var(--text-2);max-width:820px;font-size:15px}.tagline span{display:block;color:var(--text-3);font-size:13.5px;margin-top:4px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(168px,1fr));gap:12px;margin:22px 0}
.kpi{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);padding:14px 16px;box-shadow:var(--shadow);
  transition:transform .15s ease,box-shadow .15s ease}
.kpi:hover{transform:translateY(-1px);box-shadow:var(--shadow-lg)}
.kpi b{display:block;font-size:26px;letter-spacing:-.02em;font-weight:650;font-variant-numeric:tabular-nums}
.kpi span{color:var(--text-3);font-size:12.5px}
.kpi.red b{color:var(--red)}.kpi.amber b{color:var(--amber)}.kpi.green b{color:var(--green)}
.card{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);box-shadow:var(--shadow);padding:18px 20px}
.glance{display:grid;gap:8px;margin:8px 0 4px}
.rag{display:flex;gap:12px;align-items:flex-start;padding:12px 14px;border-radius:var(--r-sm);border:1px solid var(--line);background:var(--panel)}
.rag .dot{width:10px;height:10px;border-radius:50%;margin-top:6px;flex:none}
.rag.red .dot{background:var(--red);box-shadow:0 0 0 4px var(--red-soft)}.rag.amber .dot{background:var(--amber);box-shadow:0 0 0 4px var(--amber-soft)}
.rag.green .dot{background:var(--green);box-shadow:0 0 0 4px var(--green-soft)}
.rag b{font-weight:600}.rag p{margin:2px 0 0;color:var(--text-3);font-size:13px}
.next{display:flex;gap:16px;align-items:center;background:linear-gradient(180deg,var(--accent-soft),var(--panel));
  border:1px solid color-mix(in srgb,var(--accent) 30%,var(--line));border-radius:var(--r);padding:18px 20px;box-shadow:var(--shadow)}
.next .label{font-size:12px;font-weight:600;color:var(--accent);letter-spacing:.04em;text-transform:uppercase}
.next h3{margin:2px 0 4px;color:var(--text);font-size:17px}
.tablewrap{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);box-shadow:var(--shadow);overflow:auto;max-height:720px}
table{border-collapse:separate;border-spacing:0;width:100%;font-size:13.5px}
th{position:sticky;top:0;background:var(--panel-2);color:var(--text-2);font-weight:600;font-size:12px;letter-spacing:.02em;
  text-align:left;padding:10px 12px;border-bottom:1px solid var(--line);white-space:nowrap;z-index:1}
td{padding:11px 12px;border-bottom:1px solid var(--line);vertical-align:top}
tr:last-child td{border-bottom:0}tbody tr{transition:background .12s ease}tbody tr:hover{background:var(--panel-2)}
td ul{margin:0;padding-left:16px}td li{margin:2px 0}
td code{background:none;border:0;padding:0;word-break:normal;overflow-wrap:anywhere;color:var(--text)}
td:first-child{min-width:170px}table.compact td:first-child{min-width:0;width:40px}td .muted code,td.notes code{color:var(--text-3)}
table:not(.tablewrap table){background:var(--panel);border:1px solid var(--line);border-radius:var(--r)}
.pill{display:inline-flex;align-items:center;gap:5px;border-radius:999px;padding:2px 9px;font-size:11.5px;font-weight:600;
  border:1px solid transparent;white-space:nowrap}
.pill.high,.pill.red{background:var(--red-soft);color:var(--red)}.pill.medium,.pill.amber{background:var(--amber-soft);color:var(--amber)}
.pill.low,.pill.green{background:var(--green-soft);color:var(--green)}
.pill.Local{background:var(--green-soft);color:var(--green)}.pill.Global{background:var(--blue-soft);color:var(--blue)}
.pill.Both{background:var(--accent-soft);color:var(--accent)}.pill.Custom{background:var(--panel-2);color:var(--text-2)}
.seg{display:inline-flex;background:var(--panel-2);border:1px solid var(--line);border-radius:10px;padding:3px;gap:2px;margin:4px 0 12px}
.seg button{border:0;background:transparent;color:var(--text-2);padding:6px 14px;border-radius:7px;cursor:pointer;
  font:500 13px var(--sans);transition:all .15s ease}
.seg button:hover{color:var(--text)}.seg button.on{background:var(--panel);color:var(--text);box-shadow:var(--shadow)}
.notice{display:flex;gap:10px;align-items:center;background:var(--green-soft);color:var(--green);border-radius:var(--r-sm);
  padding:10px 14px;font-size:13.5px;margin:8px 0 18px}
details summary{cursor:pointer;color:var(--accent);font-size:12.5px;list-style:none}details summary::-webkit-details-marker{display:none}
details[open] summary{margin-bottom:6px}
td.fix{min-width:240px;font-size:13px}td.fix b{font-weight:600}td.notes{color:var(--text-3);font-size:12.5px;max-width:260px}
.btn{display:inline-flex;align-items:center;gap:8px;border-radius:9px;border:1px solid var(--line-2);background:var(--panel);
  color:var(--text);padding:8px 14px;font:550 13.5px var(--sans);cursor:pointer;transition:all .15s ease;box-shadow:var(--shadow)}
.btn:hover{border-color:var(--text-3);text-decoration:none}.btn.primary{background:var(--accent);border-color:var(--accent);color:#fff}
.btn.primary:hover{background:var(--accent-2)}.btn:disabled{opacity:.5;cursor:not-allowed}
.how{font-size:11.5px;color:var(--accent);background:var(--accent-soft);border-radius:6px;padding:1px 6px;font-weight:550}
.flowbox{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);overflow:auto;padding:10px;box-shadow:var(--shadow)}
.flowbox svg text{fill:var(--text)}.flowbox svg rect{fill:var(--panel)}
.legend{font-size:12.5px;color:var(--text-3)}.legend i{display:inline-block;width:26px;border-top:2px solid #486581;margin:0 6px 3px 0}
.legend i.v{border-top:2px dashed #c65d21;margin-left:10px}
footer{margin-top:48px;padding-top:18px;border-top:1px solid var(--line);color:var(--text-3);font-size:12.5px}
section{scroll-margin-top:70px}
@media print{.top{position:static}.kpi:hover{transform:none}body{background:#fff}}
"""

LOGO = '<div class="logo" aria-hidden="true">&#x25C6;</div>'

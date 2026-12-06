"""One self-contained HTML page with the latest stored results: open it by double-click, no
server needed. Rebuilt by `dashboard` and by every `daily-report`.

It shows what is stored (exchange closing prices, rule-based screening). It is not live.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "dashboard" / "dashboard.html"


def _rows(df: pd.DataFrame | None, cols: list[tuple[str, str, str]]) -> dict:
    """cols: (source column, label, type) with type text | num | money | pct | signed | action."""
    from .research import _clean
    if df is None or len(df) == 0:
        return {"columns": [{"label": c[1], "type": c[2]} for c in cols], "rows": []}
    have = [c for c in cols if c[0] in df.columns]
    data = df[[c[0] for c in have]].astype(object).where(df[[c[0] for c in have]].notna(), None)
    return {"columns": [{"label": c[1], "type": c[2]} for c in have], "rows": _clean(data.values.tolist())}


def collect() -> dict:
    from . import backtest, indices, review, scan, sectors
    from .research import _clean
    hold, detail = review.analyse()
    s = review.summary(hold)
    sc = scan.latest()
    sec = sectors.analyse(indices.load(), sectors.breadth(sc, indices.load_industry()) if sc is not None else None)
    idx = indices.load()
    market = []
    for name in ("Nifty 50", "Nifty 500", "Nifty Midcap 100", "Nifty Smallcap 100"):
        g = idx[idx["index_name"] == name].sort_values("date")
        if len(g) > 1:
            market.append({"name": name, "close": float(g["close"].iloc[-1]),
                           "chg": float((g["close"].iloc[-1] / g["close"].iloc[-2] - 1) * 100)})

    decisions = []
    for r in hold.sort_values("weight_pct", ascending=False).to_dict("records"):
        d = detail[r["stock_id"]]["decision"]
        decisions.append({"company": r["company_name"], "action": d["action"], "weight": r["weight_pct"],
                          "reasons": " ".join(d["reasons"]), "positives": d["positives"], "negatives": d["negatives"]})

    screened = sc[sc["screening_status"] == "Screened"] if sc is not None else None
    pat = rb = None
    if screened is not None and "pattern_status" in screened:
        pat = screened[screened["pattern_status"].notna() & screened["pattern"].notna()] \
            .sort_values(["pattern_confidence", "technical_score"], ascending=False)
    if screened is not None and "rb_stage" in screened:
        rb = screened[screened["rb_stage"].notna()].sort_values("rb_confidence", ascending=False)

    bt_summary, bt_meta = None, None
    if (backtest.BT_DIR / "summary.csv").exists():
        bt_summary = pd.read_csv(backtest.BT_DIR / "summary.csv")
        bt_meta = json.loads((backtest.BT_DIR / "meta.json").read_text(encoding="utf-8"))

    counts = hold["recommended_action"].value_counts().to_dict()
    return _clean({
        "generated": dt.datetime.now().isoformat(timespec="seconds"),
        "price_date": s["price_dates"][-1],
        "summary": {"invested": s["invested"], "value": s["market_value"], "pl": s["unrealized_pl"],
                    "return_pct": s["return_pct"], "day_pl": s["day_pl"], "top5": s["top5_weight_pct"],
                    "holdings": len(hold), "waiting": int(counts.get("WAIT", 0))},
        "market": market, "action_counts": counts, "decisions": decisions,
        "scan_counts": sc["screening_status"].value_counts().to_dict() if sc is not None else {},
        "backtest_meta": bt_meta,
        "tables": {
            "holdings": _rows(hold.sort_values("weight_pct", ascending=False), [
                ("supplied_symbol", "Symbol", "text"), ("company_name", "Company", "text"), ("industry", "Industry", "text"),
                ("quantity", "Qty", "num"), ("average_cost", "Avg cost", "money"), ("close", "Close", "money"),
                ("chg_1d_pct", "Day %", "signed"), ("market_value", "Value", "money"), ("unrealized_pl", "P&L", "signedmoney"),
                ("unrealized_return_pct", "Return %", "signed"), ("weight_pct", "Weight %", "pct"), ("trend", "Trend", "text"),
                ("technical_score", "Tech score", "num"), ("fundamental_score", "Fund. score", "num"),
                ("recommended_action", "Research action", "action")]),
            "sectors": _rows(sec, [
                ("sector_rank", "Rank", "num"), ("sector_name", "Sector", "text"), ("classification", "Classification", "text"),
                ("ret_1w", "1W %", "signed"), ("ret_1m", "1M %", "signed"), ("ret_3m", "3M %", "signed"),
                ("ret_6m", "6M %", "signed"), ("ret_1y", "1Y %", "signed"), ("breadth_pct", "Breadth %", "pct"),
                ("momentum_score_of_45", "Score / 45", "num")]),
            "scan": _rows(screened.sort_values("technical_score", ascending=False).head(200) if screened is not None else None, [
                ("company_name", "Company", "text"), ("nse_symbol", "NSE", "text"), ("close", "Close", "money"),
                ("technical_score", "Tech score", "num"), ("chg_1m_pct", "1M %", "signed"), ("chg_6m_pct", "6M %", "signed"),
                ("rsi_14", "RSI", "num"), ("median_turnover_cr", "Turnover Rs cr", "num"), ("trend", "Trend", "text"),
                ("breakout_status", "Breakout status", "text"), ("pattern", "Pattern", "text")]),
            "patterns": _rows(pat, [
                ("company_name", "Company", "text"), ("nse_symbol", "NSE", "text"), ("close", "Close", "money"),
                ("pattern", "Pattern", "text"), ("pattern_status", "Status", "text"), ("pattern_level", "Breakout level", "money"),
                ("pattern_confidence", "Fit score", "num"), ("technical_score", "Tech score", "num"), ("trend", "Trend", "text")]),
            "rounding": _rows(rb, [
                ("company_name", "Company", "text"), ("nse_symbol", "NSE", "text"), ("close", "Close", "money"),
                ("rb_stage", "Stage", "text"), ("rb_confidence", "Fit score", "num"), ("rb_neckline", "Neckline", "money"),
                ("rb_base_low", "Base low", "money"), ("rb_duration_days", "Days", "num"),
                ("rb_measured_target", "Measured move", "money"), ("rb_invalidation_level", "Invalidation", "money")]),
            "backtest": _rows(bt_summary, [
                ("strategy_id", "Signal", "text"), ("horizon", "Held", "text"), ("trades", "Trades", "num"),
                ("win_rate_pct", "Win %", "pct"), ("avg_net_return_pct", "Avg net %", "signed"),
                ("median_net_return_pct", "Median net %", "signed"), ("avg_benchmark_return_pct", "Nifty 50 %", "signed"),
                ("avg_excess_return_pct", "Excess %", "signed"), ("avg_max_drawdown_pct", "Avg drawdown %", "signed"),
                ("worst_trade_pct", "Worst %", "signed")]),
        },
    })


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Stock Intelligence</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--ink:#16202c;--mute:#5c6b7a;--line:#e1e6ec;--accent:#1f5fbf;--up:#0a7d3c;--down:#c0392b;--warn:#b7791f;--chip:#eef2f7}
@media(prefers-color-scheme:dark){:root{--bg:#10151b;--card:#19212b;--ink:#e8edf3;--mute:#9aa8b6;--line:#2a3542;--accent:#6aa5ff;--up:#4cc38a;--down:#ff7b72;--warn:#e3b341;--chip:#222d3a}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 "Segoe UI",system-ui,sans-serif}
header{padding:18px 24px 0}h1{margin:0;font-size:22px}.sub{color:var(--mute);margin-top:4px}
.note{margin:12px 24px 0;padding:10px 14px;border-left:4px solid var(--warn);background:var(--card);border-radius:4px;color:var(--mute)}
nav{display:flex;gap:4px;flex-wrap:wrap;padding:14px 24px 0;border-bottom:1px solid var(--line)}
nav button{border:0;background:none;color:var(--mute);padding:9px 14px;font:inherit;cursor:pointer;border-bottom:3px solid transparent}
nav button.on{color:var(--accent);border-color:var(--accent);font-weight:600}
main{padding:18px 24px 40px}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 14px}.card .k{color:var(--mute);font-size:12px}
.card .v{font-size:20px;font-weight:600;margin-top:2px;font-variant-numeric:tabular-nums}.card .s{color:var(--mute);font-size:12px}
.up{color:var(--up)}.down{color:var(--down)}section{display:none}section.on{display:block}
.wrap{background:var(--card);border:1px solid var(--line);border-radius:8px;overflow:auto;max-height:72vh}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th,td{padding:7px 10px;border-bottom:1px solid var(--line);white-space:nowrap;text-align:left}
th{position:sticky;top:0;background:var(--card);cursor:pointer;color:var(--mute);font-weight:600;font-size:12px;user-select:none}
td.n,th.n{text-align:right}tr:hover td{background:var(--chip)}
.chip{display:inline-block;padding:2px 8px;border-radius:10px;background:var(--chip);font-size:12px;font-weight:600}
.chip.good{color:var(--up)}.chip.bad{color:var(--down)}.chip.warn{color:var(--warn)}
input[type=search]{width:min(360px,100%);padding:8px 10px;margin:0 0 10px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--ink);font:inherit}
h2{font-size:16px;margin:22px 0 8px}p.cap{color:var(--mute);margin:0 0 10px;max-width:110ch}
details{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 14px;margin-bottom:8px}
summary{cursor:pointer;font-weight:600}details ul{margin:6px 0 0 18px;padding:0}.two{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.bar{height:8px;border-radius:4px;background:var(--accent);min-width:2px}.wrow{display:grid;grid-template-columns:110px 1fr 60px;gap:10px;align-items:center;padding:3px 0}
footer{color:var(--mute);padding:0 24px 30px;font-size:12px}a{color:var(--accent)}
@media(max-width:700px){.two{grid-template-columns:1fr}}
</style></head><body>
<header><h1>Stock Intelligence</h1><div class="sub" id="sub"></div></header>
<div class="note">Exchange closing prices, not live. Rule-based research support only: nothing here is a guaranteed outcome, scores are rankings and not probabilities, and no order is ever placed for you.</div>
<nav id="nav"></nav>
<main>
<section id="portfolio"><div class="cards" id="cards"></div>
<div class="two"><div><h2>Largest positions (% of portfolio)</h2><div class="card" id="weights"></div></div>
<div><h2>Market</h2><div class="cards" id="market"></div><h2>Research actions</h2><div id="actions"></div></div></div>
<h2>All holdings</h2><div data-table="holdings"></div></section>
<section id="decisions"><p class="cap">Rule-based research action for each holding. WAIT means the company's financial statements are not loaded, so no opinion is given.</p><div id="declist"></div></section>
<section id="sectors"><p class="cap">Score is out of 45: price momentum, relative strength against Nifty 500 and breadth. Earnings growth, long-term growth, government support and valuation are not measured.</p><div data-table="sectors"></div></section>
<section id="scan"><p class="cap" id="scancap"></p><div data-table="scan"></div></section>
<section id="patterns"><p class="cap">Rule-based shape detection on liquid stocks. A pattern describes past prices; patterns fail often. "Fit score" says how cleanly the shape fits the rules, not how likely it is to work. Levels and measured moves are scenarios, not targets.</p>
<h2>Rounding bottoms</h2><div data-table="rounding"></div><h2>Other chart patterns</h2><div data-table="patterns"></div></section>
<section id="backtest"><p class="cap" id="btcap"></p><div data-table="backtest"></div>
<p class="cap" style="margin-top:10px">BRK: close above the 60-day high on 1.5x volume, above the 200-day average. TRD: close crosses above the 50-day average while it is above the 200-day average. RB: rounding bottom with breakout confirmed on volume.</p></section>
</main>
<footer id="foot"></footer>
<script id="data" type="application/json">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('data').textContent);
const inr=v=>v==null?'n/a':(v<0?'-':'')+'₹'+Math.abs(Number(v)).toLocaleString('en-IN',{maximumFractionDigits:0});
const f2=v=>v==null?'':Number(v).toLocaleString('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2});
const el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
const cls=v=>v>0?'up':v<0?'down':'';
const actionKind=a=>/EXIT|REDUCE/.test(a)?'bad':/ADD|BUY/.test(a)?'good':/CAUTION|PARTIAL/.test(a)?'warn':'';
document.getElementById('sub').textContent='Prices as of '+D.price_date+' (exchange close) · page built '+D.generated.replace('T',' ');
const tabs=[['portfolio','My Portfolio'],['decisions','Decisions'],['sectors','Sectors'],['scan','Market Scan'],['patterns','Chart Patterns'],['backtest','Backtest']];
const nav=document.getElementById('nav');
function show(id){tabs.forEach(([t])=>{document.getElementById(t).classList.toggle('on',t===id)});[...nav.children].forEach(b=>b.classList.toggle('on',b.dataset.t===id));history.replaceState(null,'','#'+id);window.scrollTo(0,0)}
tabs.forEach(([id,label])=>{const b=el('button','',label);b.dataset.t=id;b.onclick=()=>show(id);nav.appendChild(b)});
function card(k,v,s,c){const d=el('div','card');d.appendChild(el('div','k',k));d.appendChild(el('div','v '+(c||''),v));if(s)d.appendChild(el('div','s',s));return d}
const S=D.summary,cards=document.getElementById('cards');
cards.appendChild(card('Portfolio value',inr(S.value),S.holdings+' holdings'));
cards.appendChild(card('Invested',inr(S.invested)));
cards.appendChild(card('Overall P&L',inr(S.pl),f2(S.return_pct)+'%',cls(S.pl)));
cards.appendChild(card('P&L on latest day',inr(S.day_pl),'',cls(S.day_pl)));
cards.appendChild(card('Top 5 weight',f2(S.top5)+'%'));
cards.appendChild(card('Awaiting financials',S.waiting+' of '+S.holdings,'shown as WAIT'));
const mk=document.getElementById('market');D.market.forEach(m=>mk.appendChild(card(m.name,f2(m.close),(m.chg>0?'+':'')+f2(m.chg)+'% on the day',cls(m.chg))));
const ac=document.getElementById('actions');Object.entries(D.action_counts).forEach(([a,n])=>{const c=el('span','chip '+actionKind(a),a+': '+n);c.style.marginRight='6px';ac.appendChild(c)});
(function(){const t=D.tables.holdings,ci=l=>t.columns.findIndex(c=>c.label===l),s=ci('Symbol'),w=ci('Weight %');const box=document.getElementById('weights');
const top=t.rows.slice(0,10),max=Math.max(...top.map(r=>r[w]||0),1);top.forEach(r=>{const row=el('div','wrow');row.appendChild(el('div','',r[s]));const b=el('div','bar');b.style.width=(r[w]/max*100)+'%';const h=el('div');h.appendChild(b);row.appendChild(h);row.appendChild(el('div','n',f2(r[w])+'%'));box.appendChild(row)})})();
function fmt(td,v,type){if(v==null){td.textContent='';return}
 if(type==='text'){td.textContent=v;return}
 if(type==='action'){td.appendChild(el('span','chip '+actionKind(String(v)),v));return}
 td.classList.add('n');
 if(type==='money')td.textContent=f2(v);else if(type==='signedmoney'){td.textContent=f2(v);td.classList.add(cls(v)||'x')}
 else if(type==='signed'){td.textContent=(v>0?'+':'')+f2(v);td.classList.add(cls(v)||'x')}
 else td.textContent=Number.isInteger(v)?v.toLocaleString('en-IN'):f2(v)}
function table(host,t){host.textContent='';if(!t.rows.length){host.appendChild(el('p','cap','Nothing to show yet.'));return}
 let rows=t.rows.slice(),sortCol=-1,asc=true;const q=el('input');q.type='search';q.placeholder='Filter '+t.rows.length+' rows…';
 const wrap=el('div','wrap'),tb=el('table'),th=el('thead'),hr=el('tr'),body=el('tbody');
 t.columns.forEach((c,i)=>{const h=el('th',c.type==='text'||c.type==='action'?'':'n',c.label);h.onclick=()=>{asc=sortCol===i?!asc:(c.type==='text');sortCol=i;draw()};hr.appendChild(h)});
 th.appendChild(hr);tb.appendChild(th);tb.appendChild(body);wrap.appendChild(tb);if(t.rows.length>12)host.appendChild(q);host.appendChild(wrap);
 function draw(){const needle=q.value.trim().toLowerCase();let r=needle?rows.filter(x=>x.some(v=>v!=null&&String(v).toLowerCase().includes(needle))):rows.slice();
  if(sortCol>=0)r.sort((a,b)=>{const x=a[sortCol],y=b[sortCol];if(x==null)return 1;if(y==null)return -1;return (typeof x==='number'&&typeof y==='number'?x-y:String(x).localeCompare(String(y)))*(asc?1:-1)});
  body.textContent='';r.forEach(x=>{const tr=el('tr');x.forEach((v,i)=>{const td=el('td');fmt(td,v,t.columns[i].type);tr.appendChild(td)});body.appendChild(tr)})}
 q.oninput=draw;draw()}
document.querySelectorAll('[data-table]').forEach(h=>table(h,D.tables[h.dataset.table]));
const dl=document.getElementById('declist');D.decisions.forEach(d=>{const x=el('details'),s=el('summary');s.appendChild(el('span','',d.company+'  '));s.appendChild(el('span','chip '+actionKind(d.action),d.action));s.appendChild(el('span','sub','  '+f2(d.weight)+'% of portfolio'));x.appendChild(s);x.appendChild(el('p','',d.reasons));
 const two=el('div','two');[['Positives',d.positives],['Negatives',d.negatives]].forEach(([t,l])=>{const c=el('div');c.appendChild(el('strong','',t));const u=el('ul');(l.length?l:['None recorded']).forEach(i=>u.appendChild(el('li','',i)));c.appendChild(u);two.appendChild(c)});x.appendChild(two);dl.appendChild(x)});
document.getElementById('scancap').textContent='Automated price screening of every eligible NSE/BSE equity, not company research. Top 200 by technical score shown. Status counts: '+Object.entries(D.scan_counts).map(([k,v])=>k+' '+v.toLocaleString('en-IN')).join(', ')+'.';
const M=D.backtest_meta;document.getElementById('btcap').textContent=M?('Past signals on stored prices from '+M.history_from+' to '+M.history_to+' ('+M.trading_days+' trading days). Entry at the next day’s open, '+M.round_trip_cost_pct+'% cost per round trip, benchmark '+M.benchmark+'. Under two years and one market phase: weak evidence that says nothing certain about future returns.'):'No backtest has been run yet.';
document.getElementById('foot').textContent='Sources: NSE and BSE daily price files, NSE index files, your broker snapshot and recorded trades. Rebuild this page with: python -m stockintel dashboard (or daily-report). Interactive charts: the Streamlit app.';
show(tabs.some(([t])=>'#'+t===location.hash)?location.hash.slice(1):'portfolio');
</script></body></html>
"""


def build(path: Path = PAGE) -> Path:
    payload = json.dumps(collect(), ensure_ascii=False, default=str).replace("<", "\\u003c")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(TEMPLATE.replace("__DATA__", payload), encoding="utf-8")
    return path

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
        bt_summary["signal_name"] = bt_summary["strategy_id"].map(
            {"BRK": "Breakout to a 60-day high on heavy volume", "TRD": "Price crossing above its 50-day average in an uptrend",
             "RB": "Rounding-bottom breakout"})
        bt_summary["horizon"] = bt_summary["horizon"].map({"1M": "1 month", "3M": "3 months", "6M": "6 months", "1Y": "1 year"})
        bt_meta = json.loads((backtest.BT_DIR / "meta.json").read_text(encoding="utf-8"))

    counts = hold["recommended_action"].value_counts().to_dict()

    from . import ai
    reviews = ai.load_all()
    hold = hold.copy()
    hold["ai_action"] = hold["supplied_symbol"].map(lambda s: reviews[s]["action"] if s in reviews else None)
    hold["ai_confidence"] = hold["supplied_symbol"].map(lambda s: reviews[s]["confidence"] if s in reviews else None)
    weight = hold.set_index("supplied_symbol")["weight_pct"].to_dict()
    rule = hold.set_index("supplied_symbol")["recommended_action"].to_dict()
    from . import watch
    eye_meta = json.loads(watch.EYE_FILE.read_text(encoding="utf-8")) if watch.EYE_FILE.exists() else None
    eye_table = watch.keep_on_eye_table(eye_meta) if eye_meta else pd.DataFrame()
    eye = {"meta": {k: eye_meta[k] for k in ("built_on", "scan_date", "criteria", "shortlisted", "researched")}
           if eye_meta else None, "rows": _clean(eye_table.to_dict("records"))}
    port = ai.load_portfolio_review()
    acts = {s: a for s, a in ai.final_actions(reviews, port or {}).items() if s in weight}
    by_symbol = {h["symbol"]: h for h in (port or {}).get("holdings", [])}
    name_of = hold.set_index("supplied_symbol")["company_name"].to_dict()
    verdict_groups = [{"name": name, "rows": sorted(
        [{"symbol": s, "company": name_of.get(s, s), "weight": weight.get(s),
          "rank": by_symbol.get(s, {}).get("conviction_rank"),
          "reason": by_symbol.get(s, {}).get("reason") or (reviews[s]["summary"] if s in reviews else "")}
         for s in symbols], key=lambda h: (h["rank"] is None, h["rank"] or 0, -(h["weight"] or 0)))}
        for name, symbols in ai.grouped(acts)]
    ai_cards = [{**r, "weight": weight.get(s), "rule_action": rule.get(s), "final_action": acts.get(s, r["action"])}
                for s, r in sorted(reviews.items(), key=lambda kv: -(weight.get(kv[0]) or 0)) if s in weight]
    news = ai.news_table({s: r for s, r in reviews.items() if s in weight})
    if len(news):
        news = news.sort_values("date", ascending=False, na_position="last")
    alloc = hold.groupby("sector")["weight_pct"].agg(["sum", "count"]).sort_values("sum", ascending=False)
    sector_alloc = [{"sector": k, "weight": float(v["sum"]), "stocks": int(v["count"])} for k, v in alloc.iterrows()]

    def crossed(col):
        if screened is None or col not in screened:
            return None
        return screened[screened[col] == True].sort_values("technical_score", ascending=False)   # noqa: E712
    surge = None
    if screened is not None and "volume_signal" in screened:
        surge = screened[screened["volume_signal"].astype(str).str.startswith("Buying surge")] \
            .sort_values("technical_score", ascending=False).head(150)
    signal_cols = [("company_name", "Company", "text"), ("nse_symbol", "NSE", "text"), ("close", "Close", "money"),
                   ("ma_cross", "50 / 200-day average", "text"), ("golden_cross_date", "Golden cross on", "text"),
                   ("ma_gap_pct", "50 vs 200 DMA %", "signed"), ("volume_signal", "Volume", "text"),
                   ("technical_score", "Tech score", "num"), ("chg_1m_pct", "1M %", "signed"),
                   ("median_turnover_cr", "Turnover Rs cr", "num")]
    return _clean({
        "ai": ai_cards, "eye": eye, "portfolio_review": port, "verdict_groups": verdict_groups, "sector_alloc": sector_alloc,
        "generated": dt.datetime.now().isoformat(timespec="seconds"),
        "price_date": s["price_dates"][-1],
        "summary": {"invested": s["invested"], "value": s["market_value"], "pl": s["unrealized_pl"],
                    "return_pct": s["return_pct"], "day_pl": s["day_pl"], "top5": s["top5_weight_pct"],
                    "holdings": len(hold), "waiting": int(counts.get("WAIT", 0)), "ai_reviews": len(ai_cards),
                    "financials_loaded": int(hold["fundamental_score"].notna().sum())},
        "market": market, "action_counts": counts, "decisions": decisions,
        "scan_counts": sc["screening_status"].value_counts().to_dict() if sc is not None else {},
        "backtest_meta": bt_meta,
        "tables": {
            "holdings": _rows(hold.sort_values("weight_pct", ascending=False), [
                ("supplied_symbol", "Symbol", "text"), ("company_name", "Company", "text"), ("sector", "Sector", "text"),
                ("quantity", "Qty", "num"), ("average_cost", "Avg cost", "money"), ("close", "Close", "money"),
                ("chg_1d_pct", "Day %", "signed"), ("market_value", "Value", "money"), ("unrealized_pl", "P&L", "signedmoney"),
                ("unrealized_return_pct", "Return %", "signed"), ("weight_pct", "Weight %", "pct"), ("trend", "Trend", "text"),
                ("technical_score", "Tech score", "num"),
                ("recommended_action", "Chart-rule action", "action"), ("ai_action", "AI analyst view", "action"),
                ("ai_confidence", "AI confidence", "text")]),
            "holding_signals": _rows(hold.sort_values("weight_pct", ascending=False), [
                ("supplied_symbol", "Symbol", "text"), ("sector", "Sector", "text"), ("business", "Business", "text"),
                ("close", "Close", "money"), ("dma_50", "50 DMA", "money"), ("dma_200", "200 DMA", "money"),
                ("ma_cross", "50 / 200-day average", "text"), ("volume_signal", "Volume", "text"),
                ("volume_ratio", "Volume vs 20-day avg", "num"), ("rsi_14", "RSI", "num"), ("trend", "Trend", "text"),
                ("recommended_action", "Chart-rule action", "action")]),
            "golden": _rows(crossed("recent_golden_cross"), signal_cols),
            "approaching": _rows(crossed("approaching_golden_cross"), signal_cols),
            "death": _rows(crossed("recent_death_cross"), signal_cols),
            "surge": _rows(surge, signal_cols),
            "news": _rows(news if len(news) else None, [
                ("date", "Date", "text"), ("symbol", "Holding", "text"), ("type", "Type", "text"),
                ("headline", "Headline", "wrap"), ("impact", "Impact (AI reading)", "wrap"),
                ("source_name", "Source", "text"), ("source_url", "Link", "link")]),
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
                ("signal_name", "Signal tested", "text"), ("horizon", "Held for", "text"), ("trades", "Trades", "num"),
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
<div><h2>Market</h2><div class="cards" id="market"></div><h2>Chart-rule actions</h2><div id="actions"></div>
<h2>By sector (% of portfolio)</h2><div class="card" id="alloc"></div></div></div>
<h2>All holdings</h2><p class="cap">"Chart-rule action" comes from fixed rules on price, moving averages and volume. "AI analyst view" comes from the AI review, which also reads results, concall reports and news on the web. When they disagree, open the AI Suggestions tab and read why.</p><div data-table="holdings"></div></section>
<section id="verdict"><p class="cap">What the AI would do with each holding, and its conclusion, order book and future growth for each. Built from public web pages and the stored prices. It is an opinion: it can be wrong or out of date, management guidance is a statement and not a fact, no call recording was listened to, nothing is guaranteed and no order is placed.</p><div id="verdictbox"></div></section>
<section id="eye"><p class="cap">Stocks you do not own where the chart timing looks good and the AI then researched the business on the web: growth, valuation, order book, risks and whether there is a multibagger case. These are candidates to research further, not predictions: most candidates do not become multibaggers. The app has no financial statements for the whole market, so companies outside the timing shortlist were not checked on valuation. To ask about any other company, use "Ask the AI" in the app or: python -m stockintel ask COMPANY</p><div id="eyebox"></div></section>
<section id="ai"><p class="cap" id="aicap"></p><div id="ailist"></div></section>
<section id="decisions"><p class="cap">Action from fixed rules for each holding. Where a company's financial statements are not loaded the action is based on the chart alone (price, 50 and 200-day averages, crossovers, volume) and says so: it has not checked the business.</p><div id="declist"></div></section>
<section id="signals"><p class="cap">Golden cross: the 50-day average moved above the 200-day average, a sign the longer trend has turned up. Death cross: the reverse. A buying surge is a rising day on at least twice the usual volume. These describe what has already happened; crossovers come late and sometimes reverse. Market lists cover liquid stocks only and are screening, not company research.</p>
<h2>Your holdings</h2><div data-table="holding_signals"></div>
<h2>Market: golden cross in the last 30 trading days</h2><div data-table="golden"></div>
<h2>Market: close to a golden cross (50-day average within 2% below the 200-day and rising)</h2><div data-table="approaching"></div>
<h2>Market: buying surge in the last 5 days</h2><div data-table="surge"></div>
<h2>Market: death cross in the last 30 trading days</h2><div data-table="death"></div></section>
<section id="news"><p class="cap">Found by the AI review through web search, each with its source link. This is not an official exchange feed and can miss things. Concall summaries come from written reports of the call; no recording was listened to.</p>
<h2>Concall summaries</h2><div id="calls"></div><h2>News and announcements</h2><div data-table="news"></div></section>
<section id="sectors"><p class="cap">Score is out of 45: price momentum, relative strength against Nifty 500 and breadth. Earnings growth, long-term growth, government support and valuation are not measured.</p><div data-table="sectors"></div></section>
<section id="scan"><p class="cap" id="scancap"></p><div data-table="scan"></div></section>
<section id="patterns"><p class="cap">Rule-based shape detection on liquid stocks. A pattern describes past prices; patterns fail often. "Fit score" says how cleanly the shape fits the rules, not how likely it is to work. Levels and measured moves are scenarios, not targets.</p>
<h2>Rounding bottoms</h2><div data-table="rounding"></div><h2>Other chart patterns</h2><div data-table="patterns"></div></section>
<section id="backtest"><p class="cap" id="btcap"></p><div data-table="backtest"></div>
</section>
<section id="help"><h2>What the words mean</h2><div class="card"><dl id="gloss"></dl></div></section>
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
const tabs=[['portfolio','My Portfolio'],['verdict','AI Portfolio Review'],['eye','Keep on Eye'],['ai','AI Suggestions'],['decisions','Chart-rule Decisions'],['signals','Crossovers & Volume'],['news','News & Concalls'],['sectors','Sectors'],['scan','Market Scan'],['patterns','Chart Patterns'],['backtest','Backtest'],['help','Help']];
const nav=document.getElementById('nav');
function show(id){tabs.forEach(([t])=>{document.getElementById(t).classList.toggle('on',t===id)});[...nav.children].forEach(b=>b.classList.toggle('on',b.dataset.t===id));history.replaceState(null,'','#tab-'+id);window.scrollTo(0,0)}
tabs.forEach(([id,label])=>{const b=el('button','',label);b.dataset.t=id;b.onclick=()=>show(id);nav.appendChild(b)});
function card(k,v,s,c){const d=el('div','card');d.appendChild(el('div','k',k));d.appendChild(el('div','v '+(c||''),v));if(s)d.appendChild(el('div','s',s));return d}
const S=D.summary,cards=document.getElementById('cards');
cards.appendChild(card('Portfolio value',inr(S.value),S.holdings+' holdings'));
cards.appendChild(card('Invested',inr(S.invested)));
cards.appendChild(card('Overall P&L',inr(S.pl),f2(S.return_pct)+'%',cls(S.pl)));
cards.appendChild(card('P&L on latest day',inr(S.day_pl),'',cls(S.day_pl)));
cards.appendChild(card('Top 5 weight',f2(S.top5)+'%'));
cards.appendChild(card('AI reviews',S.ai_reviews+' of '+S.holdings,'financial statements loaded: '+S.financials_loaded));
(function(){const box=document.getElementById('alloc'),max=Math.max(...D.sector_alloc.map(a=>a.weight),1);D.sector_alloc.forEach(a=>{const row=el('div','wrow');row.style.gridTemplateColumns='190px 1fr 60px';row.appendChild(el('div','',a.sector+' ('+a.stocks+')'));const b=el('div','bar');b.style.width=(a.weight/max*100)+'%';const h=el('div');h.appendChild(b);row.appendChild(h);row.appendChild(el('div','n',f2(a.weight)+'%'));box.appendChild(row)})})();
function link(url,text){const a=el('a','',text||'source');if(/^https?:\/\//i.test(url||'')){a.href=url;a.target='_blank';a.rel='noopener noreferrer'}return a}
function list(title,items){const c=el('div');c.appendChild(el('strong','',title));const u=el('ul');(items&&items.length?items:['Nothing recorded']).forEach(i=>u.appendChild(el('li','',i)));c.appendChild(u);return c}
document.getElementById('aicap').textContent=D.ai.length?('AI analyst opinion for each holding, largest position first. The AI was given the stored price facts and searched the web for results, concall reports and news; every item it kept has a source link. It is an opinion built on public web pages: it can be wrong or out of date, it has not listened to any call, and nothing is guaranteed. '+D.ai.length+' of '+S.holdings+' holdings reviewed. Refresh with: python -m stockintel ai-review'):'No AI review has been run yet. Run: python -m stockintel ai-review';
const al=document.getElementById('ailist'),cl=document.getElementById('calls');
D.ai.forEach(r=>{const x=el('details'),s=el('summary');s.appendChild(el('span','',r.company_name+'  '));s.appendChild(el('span','chip '+actionKind(r.action),r.action));
 s.appendChild(el('span','sub','  '+r.confidence+' confidence · '+f2(r.weight)+'% of portfolio · reviewed '+r.reviewed_on+(r.rule_action?' · chart rules say '+r.rule_action:'')));x.appendChild(s);
 x.appendChild(el('p','',r.summary));if(r.thesis){x.appendChild(el('strong','','Thesis'));x.appendChild(el('p','',r.thesis))}
 const two=el('div','two');two.appendChild(list('Reasons for',r.reasons_for));two.appendChild(list('Reasons against',r.reasons_against));x.appendChild(two);
 x.appendChild(list('What would change this view',r.what_would_change_this_view));
 if(r.latest_results){const L=r.latest_results,p=el('p');p.appendChild(el('strong','','Latest results ('+(L.period||'period not stated')+'): '));p.appendChild(document.createTextNode([L.headline,L.revenue_growth_yoy&&('Revenue '+L.revenue_growth_yoy),L.profit_growth_yoy&&('Profit '+L.profit_growth_yoy),L.margin_comment].filter(Boolean).join(' · ')+' '));p.appendChild(link(L.source_url));x.appendChild(p)}
 if(r.concall){const C=r.concall,p=el('p');p.appendChild(el('strong','','Concall '+(C.quarter||'')+(C.date?' ('+C.date+')':'')+': '));p.appendChild(link(C.source_url,'source'));x.appendChild(p);x.appendChild(list('Highlights',C.highlights));if(C.guidance)x.appendChild(el('p','','Guidance: '+C.guidance));if(C.order_book)x.appendChild(el('p','','Order book: '+C.order_book));
  const y=el('details'),ys=el('summary');ys.appendChild(el('span','',r.company_name+'  '));ys.appendChild(el('span','sub',(C.quarter||'')+(C.date?' · '+C.date:'')));y.appendChild(ys);y.appendChild(list('Highlights',C.highlights));if(C.guidance)y.appendChild(el('p','','Guidance: '+C.guidance));if(C.order_book)y.appendChild(el('p','','Order book: '+C.order_book));if(C.risks_mentioned)y.appendChild(el('p','','Risks mentioned: '+C.risks_mentioned));y.appendChild(link(C.source_url,'Open source'));cl.appendChild(y)}
 if(r.news&&r.news.length){const c=el('div');c.appendChild(el('strong','','News'));const u=el('ul');r.news.forEach(n=>{const li=el('li','',(n.date||'')+': '+n.headline+(n.impact?' — '+n.impact:'')+' ');li.appendChild(link(n.source_url,n.source_name||'source'));u.appendChild(li)});c.appendChild(u);x.appendChild(c)}
 if(r.sector_view)x.appendChild(el('p','','Sector view: '+r.sector_view));x.appendChild(list('What the AI could not find or confirm',r.data_gaps));al.appendChild(x)});
if(!cl.children.length)cl.appendChild(el('p','cap','No concall summary with a source has been found yet.'));
(function(){const box=document.getElementById('eyebox'),E=D.eye;
 if(!E.meta||!E.rows.length){box.appendChild(el('p','cap','No list yet. Run: python -m stockintel keep-on-eye'));return}
 box.appendChild(el('p','cap','Built '+E.meta.built_on+' from the market scan of '+E.meta.scan_date+': '+E.meta.shortlisted+' shortlisted, '+E.meta.researched+' researched. '+E.meta.criteria));
 const kind=v=>v==='AVOID'?'bad':v==='KEEP ON EYE'?'warn':'good';
 E.rows.forEach(r=>{const d=el('div','card');d.style.marginBottom='10px';const h=el('p');h.appendChild(el('strong','',r.rank+'. '+r.company_name+'  '));h.appendChild(el('span','chip '+kind(r.verdict),r.verdict));h.appendChild(el('span','sub','  '+r.confidence+' confidence · '+(r.industry||'industry not classified')+' · close '+f2(r.close)+' · tech score '+f2(r.technical_score)));d.appendChild(h);
  [['Multibagger case',r.multibagger_potential+(r.multibagger_why?'. '+r.multibagger_why:''),null],['Valuation',r.valuation+(r.valuation_detail?'. '+r.valuation_detail:''),r.valuation_source_url],['Why the timing looks good',r.timing,null],['Conclusion',r.conclusion,null],['Future growth',r.future_growth,null],['Order book',r.order_book,null]].forEach(([k,v,u])=>{if(!v)return;const p=el('p');p.appendChild(el('strong','',k+': '));p.appendChild(document.createTextNode(v+' '));if(u)p.appendChild(link(u));d.appendChild(p)});box.appendChild(d)});
})();
(function(){const box=document.getElementById('verdictbox'),P=D.portfolio_review,name={};D.ai.forEach(r=>name[r.symbol]=r.company_name);
 if(P){box.appendChild(el('h2','','Overall'));box.appendChild(el('p','',P.overall));if(P.concentration)box.appendChild(el('p','',P.concentration));
  const two=el('div','two');two.appendChild(list('Strengths',P.strengths));two.appendChild(list('Risks',P.risks));box.appendChild(two);
  const t2=el('div','two');t2.appendChild(list('Add to these first, if you have new money',P.add_first.map(s=>name[s]||s)));t2.appendChild(list('Cut these first, if you need cash or want less risk',P.trim_first.map(s=>name[s]||s)));box.appendChild(t2);
  box.appendChild(el('p','cap','Portfolio review dated '+P.reviewed_on+', from '+P.holdings_reviewed+' of '+P.holdings_total+' holdings.'))}
 else box.appendChild(el('p','cap','No whole-portfolio review yet, so each holding is grouped by its own AI action. Run: python -m stockintel portfolio-ai-review'));
 box.appendChild(el('h2','','What to do with each holding'));
 D.verdict_groups.forEach(g=>{if(!g.rows.length)return;const d=el('div','card');d.style.marginBottom='10px';const h=el('p');h.appendChild(el('span','chip '+actionKind(g.name.toUpperCase().replace('PARTIAL SELL','PARTIAL').replace('ACCUMULATE','ADD')),g.name+': '+g.rows.length));d.appendChild(h);const u=el('ul');g.rows.forEach(r=>{const li=el('li');li.appendChild(el('strong','',r.company+' '));li.appendChild(el('span','sub','('+f2(r.weight)+'% of portfolio'+(r.rank?' · conviction rank '+r.rank:'')+') '));li.appendChild(document.createTextNode(r.reason||''));u.appendChild(li)});d.appendChild(u);box.appendChild(d)});
 if(P&&P.watch_next&&P.watch_next.length)box.appendChild(list('Watch next',P.watch_next));
 box.appendChild(el('h2','','Conclusion, order book and future growth'));let shown=0;
 D.ai.forEach(r=>{const f=r.final_view;if(!f)return;shown++;const d=el('div','card');d.style.marginBottom='10px';const h=el('p');h.appendChild(el('strong','',r.company_name+'  '));h.appendChild(el('span','chip '+actionKind(r.final_action),r.final_action));h.appendChild(el('span','sub','  '+f2(r.weight)+'% of portfolio · reviewed '+r.reviewed_on));d.appendChild(h);
  [['Conclusion',f.conclusion||r.summary,null],['Order book'+(f.order_book_as_of&&f.order_book_source_url?' (as of '+f.order_book_as_of+')':''),f.order_book,f.order_book_source_url],['Future growth',f.future_growth,f.future_growth_source_url]].forEach(([k,v,u])=>{const p=el('p');p.appendChild(el('strong','',k+': '));p.appendChild(document.createTextNode((v||'Not found')+' '));if(u)p.appendChild(link(u));d.appendChild(p)});box.appendChild(d)});
 if(!shown)box.appendChild(el('p','cap','Not available yet. Run: python -m stockintel ai-review'));
})();
[['Chart-rule action','Decided by fixed rules from the price chart: trend, 50 and 200-day averages, crossovers and volume. It has not looked at the business unless financial statements are loaded.'],
 ['AI analyst view','Opinion from the AI review, which reads results, concall reports and news on the web as well as the chart. BUY MORE = add now; ACCUMULATE ON DIPS = add on falls; HOLD = keep, no change; HOLD WITH CAUTION = keep but watch the risks named; BOOK PARTIAL PROFIT = sell part; REDUCE = cut the position; EXIT = sell all; WAIT = too little evidence.'],
 ['ADD / ADD ON CORRECTION','The chart supports buying more now / buying more after a pullback towards the 50-day average.'],
 ['DMA (50 DMA, 200 DMA)','Day moving average: the average closing price of the last 50 or 200 trading days.'],
 ['Golden cross / death cross','The 50-day average moving above / below the 200-day average. Often read as the long trend turning up / down.'],
 ['Uptrend / Downtrend','Price above / below both its 50 and 200-day averages.'],
 ['RSI','A 0 to 100 momentum gauge. Above about 70 the price has run up fast; below about 30 it has fallen fast.'],
 ['Tech score','0 to 100 ranking from trend, relative strength, momentum, distance from the 52-week high and volume. A ranking, not a probability.'],
 ['Breakout','Price closing above a level it had failed to cross before.'],
 ['Rounding bottom','A long, saucer-shaped base: a fall, a flat period and a gradual recovery to the earlier high (the neckline).'],
 ['Fit score','How cleanly a chart shape matches the rules. Not the chance that it works.'],
 ['Backtest','A check of how a signal would have done in the past. Three signals are tested: a breakout to a 60-day high on heavy volume, the price crossing above its 50-day average in an uptrend, and a rounding-bottom breakout.'],
 ['Win %, Excess %','Share of past trades that made money after costs; and the average return above the Nifty 50 over the same dates.'],
 ['Concall','The conference call a company holds with investors after its quarterly results.'],
 ['Sector score / 45','Sector ranking from index momentum, strength against Nifty 500 and breadth only.']
].forEach(([t,d])=>{const g=document.getElementById('gloss');const dt=el('dt','',t);dt.style.fontWeight='600';dt.style.marginTop='8px';g.appendChild(dt);const dd=el('dd','',d);dd.style.margin='0';dd.style.color='var(--mute)';g.appendChild(dd)});
const mk=document.getElementById('market');D.market.forEach(m=>mk.appendChild(card(m.name,f2(m.close),(m.chg>0?'+':'')+f2(m.chg)+'% on the day',cls(m.chg))));
const ac=document.getElementById('actions');Object.entries(D.action_counts).forEach(([a,n])=>{const c=el('span','chip '+actionKind(a),a+': '+n);c.style.marginRight='6px';ac.appendChild(c)});
(function(){const t=D.tables.holdings,ci=l=>t.columns.findIndex(c=>c.label===l),s=ci('Symbol'),w=ci('Weight %');const box=document.getElementById('weights');
const top=t.rows.slice(0,10),max=Math.max(...top.map(r=>r[w]||0),1);top.forEach(r=>{const row=el('div','wrow');row.appendChild(el('div','',r[s]));const b=el('div','bar');b.style.width=(r[w]/max*100)+'%';const h=el('div');h.appendChild(b);row.appendChild(h);row.appendChild(el('div','n',f2(r[w])+'%'));box.appendChild(row)})})();
function fmt(td,v,type){if(v==null){td.textContent='';return}
 if(type==='text'){td.textContent=v;return}
 if(type==='wrap'){td.textContent=v;td.style.whiteSpace='normal';td.style.minWidth='260px';return}
 if(type==='link'){td.appendChild(link(String(v),'open'));return}
 if(type==='action'){td.appendChild(el('span','chip '+actionKind(String(v)),v));return}
 td.classList.add('n');
 if(type==='money')td.textContent=f2(v);else if(type==='signedmoney'){td.textContent=f2(v);td.classList.add(cls(v)||'x')}
 else if(type==='signed'){td.textContent=(v>0?'+':'')+f2(v);td.classList.add(cls(v)||'x')}
 else td.textContent=Number.isInteger(v)?v.toLocaleString('en-IN'):f2(v)}
function table(host,t){host.textContent='';if(!t.rows.length){host.appendChild(el('p','cap','Nothing to show yet.'));return}
 let rows=t.rows.slice(),sortCol=-1,asc=true;const q=el('input');q.type='search';q.placeholder='Filter '+t.rows.length+' rows…';
 const wrap=el('div','wrap'),tb=el('table'),th=el('thead'),hr=el('tr'),body=el('tbody');
 t.columns.forEach((c,i)=>{const h=el('th',c.type==='text'||c.type==='action'?'':'n',c.label);h.onclick=()=>{asc=sortCol===i?!asc:(c.type==='text');sortCol=i;draw()};hr.appendChild(h)});const isText=c=>['text','action','wrap','link'].includes(c.type);[...hr.children].forEach((h,i)=>{if(isText(t.columns[i]))h.className=''});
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
show(tabs.some(([t])=>'#tab-'+t===location.hash)?location.hash.slice(5):'portfolio');
</script></body></html>
"""


def build(path: Path = PAGE) -> Path:
    payload = json.dumps(collect(), ensure_ascii=False, default=str).replace("<", "\\u003c")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(TEMPLATE.replace("__DATA__", payload), encoding="utf-8")
    return path

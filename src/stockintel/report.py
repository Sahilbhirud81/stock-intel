"""Daily pipeline and written reports. Runs without any AI service: data, calculations and
rule-based screening only. Each step is isolated so one failure does not stop the rest."""
from __future__ import annotations

import datetime as dt
import json
import traceback
from pathlib import Path

import pandas as pd

from . import fincalc as fc

ROOT = Path(__file__).resolve().parents[2]
REPORT_DIR = ROOT / "data" / "reports"
PROGRESS_FILE = ROOT / "progress" / "job-status.js"


def _status(job: str, steps: list[dict], state: str) -> None:
    """Write live job status for progress.html."""
    payload = {"job": job, "state": state, "updated": dt.datetime.now().isoformat(timespec="seconds"), "steps": steps}
    PROGRESS_FILE.write_text("window.JOB_STATUS = " + json.dumps(payload, indent=2) + ";\n", encoding="utf-8")


AI_REFRESH_DAYS = 7


def run_pipeline(sync: bool = True, ai_reviews: bool = True) -> list[dict]:
    """Post-market run: prices, indices, universe, scan, workbook, report, sync."""
    from . import indices, prices, scan, sources, universe, workbook
    from . import sync as sync_mod
    steps: list[dict] = []

    def step(name, fn):
        entry = {"step": name, "status": "running", "detail": ""}
        steps.append(entry)
        _status("daily-report", steps, "running")
        try:
            entry["detail"] = str(fn() or "")
            entry["status"] = "done"
        except Exception as exc:
            entry["status"], entry["detail"] = "failed", f"{exc}"
            traceback.print_exc()
        _status("daily-report", steps, "running")

    def do_prices():
        s = prices.update(days_back=10)
        return f"saved {len(s['saved'])} day(s), {len(s['errors'])} error(s); latest {prices.available_dates()[-1]}"

    def do_indices():
        s = indices.update()
        return f"saved {s['saved']} day(s), {len(s['errors'])} error(s)"

    def do_universe():
        bse = prices.latest()
        bse = bse[bse["exchange"] == "BSE"]
        u = universe.build(sources.nse_equity_list(), sources.nse_sme_list(), bse, as_of=bse["date"].iloc[0])
        universe.save(u)
        return f"{len(u)} ISINs"

    def do_scan():
        df, s = scan.run()
        scan.save(df, s)
        return f"{s['screened']} scored of {s['eligible']} eligible; {s['rounding_bottoms']} rounding bottoms"

    def do_workbook():
        out = workbook.update()
        return out["workbook"].name

    step("Download prices", do_prices)
    step("Download index closes", do_indices)
    step("Refresh universe", do_universe)
    def do_ai():
        from . import ai
        results = ai.review_holdings(max_age_days=AI_REFRESH_DAYS, workers=4)
        if not results:
            return f"all reviews are under {AI_REFRESH_DAYS} days old"
        ok = sum(r["status"] == "ok" for r in results)
        if ok == 0:
            raise RuntimeError(results[0]["status"])
        whole = ai.review_portfolio()
        return f"{ok} of {len(results)} holdings reviewed; portfolio review: {whole['status']}"

    step("Market scan", do_scan)
    if ai_reviews:
        step(f"AI reviews older than {AI_REFRESH_DAYS} days", do_ai)
    step("Excel workbook and exports", do_workbook)
    step("Post-market report", lambda: post_market().name)
    def do_notify():
        from . import notify
        if not notify.channels():
            return "not configured (see .env.example)"
        result = notify.send(*notify.daily_message())
        if any(v != "sent" for v in result.values()):
            raise RuntimeError("; ".join(f"{k}: {v}" for k, v in result.items()))
        return ", ".join(result)

    def do_dashboard():
        from . import dashboard
        return dashboard.build().name

    step("HTML dashboard", do_dashboard)
    step("Notifications", do_notify)
    if sync:
        step("Sync with GitHub", lambda: sync_mod.sync(f"Daily run {dt.date.today()}"))
    _status("daily-report", steps, "failed" if any(s["status"] == "failed" for s in steps) else "done")
    return steps


def _money(v) -> str:
    return f"₹{v:,.0f}" if fc.ok(v) else "n/a"


def _table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_None._\n"
    lines = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join(f"{v:,.2f}" if isinstance(v, float) and fc.ok(v) else ("" if not fc.ok(v) else str(v))
                                         for v in row) + " |")
    return "\n".join(lines) + "\n"


def post_market() -> Path:
    from . import decisions, indices, review, scan, sectors
    hold, detail = review.analyse()
    review.log_actions(hold)
    s = review.summary(hold)
    sc = scan.latest()
    sec = sectors.analyse(indices.load(), sectors.breadth(sc, indices.load_industry()) if sc is not None else None)
    idx = indices.load()
    date = s["price_dates"][-1]
    out = [f"# Post-market report: {date}", "",
           f"Generated {dt.datetime.now().isoformat(timespec='seconds')}. Prices are exchange closing prices for "
           f"{date}, not live prices. Research support only; nothing here is a guaranteed outcome.", ""]

    out += ["## 1. Portfolio summary", "",
            f"- Invested: {_money(s['invested'])}",
            f"- Market value: {_money(s['market_value'])}",
            f"- P&L on the day: {_money(s['day_pl'])}",
            f"- Overall P&L: {_money(s['unrealized_pl'])} ({s['return_pct']:.2f}%)",
            f"- Top 5 holdings: {s['top5_weight_pct']:.1f}% of the portfolio; top 10: {s['top10_weight_pct']:.1f}%"]
    for name in ("Nifty 50", "Nifty 500"):
        g = idx[idx["index_name"] == name].sort_values("date")
        if len(g) > 1:
            out.append(f"- {name}: {g['close'].iloc[-1]:,.2f} ({(g['close'].iloc[-1] / g['close'].iloc[-2] - 1) * 100:+.2f}% on the day)")
    day = hold.dropna(subset=["chg_1d_pct"]).sort_values("chg_1d_pct")
    out += ["", "Biggest falls: " + ", ".join(f"{r.supplied_symbol} {r.chg_1d_pct:+.1f}%" for r in day.head(3).itertuples()),
            "", "Biggest rises: " + ", ".join(f"{r.supplied_symbol} {r.chg_1d_pct:+.1f}%" for r in day.tail(3).iloc[::-1].itertuples()), ""]

    view = hold[["supplied_symbol", "close", "chg_1d_pct", "unrealized_pl", "unrealized_return_pct", "weight_pct",
                 "trend", "fundamental_score", "technical_score", "recommended_action"]].copy()
    view.columns = ["Holding", "Close", "Day %", "P&L", "Return %", "Weight %", "Technical trend", "Fundamental score",
                    "Technical score", "Research action"]
    out += ["## 2. All holdings", "", _table(view.sort_values("Weight %", ascending=False))]

    out += ["## 3. Required actions", ""]
    order = ["EXIT", "REDUCE", "PARTIAL PROFIT BOOKING", "ADD", "ADD ON CORRECTION", "HOLD WITH CAUTION"]
    acted = hold[hold["recommended_action"].isin(order)]
    if acted.empty:
        out.append("No action is supported by the evidence today.")
    for action in order:
        for r in acted[acted["recommended_action"] == action].to_dict("records"):
            d = detail[r["stock_id"]]["decision"]
            out += [f"### {r['company_name']}: {action}", "", " ".join(d["reasons"]), "",
                    "Positives: " + ("; ".join(d["positives"]) or "none recorded"), "",
                    "Negatives: " + ("; ".join(d["negatives"]) or "none recorded"), ""]
            for key, lv in d["levels"].items():
                v = lv["value"]
                text = f"{v[0]:,.2f} to {v[1]:,.2f}" if isinstance(v, tuple) else (f"{v:,.2f}" if fc.ok(v) else "n/a")
                out.append(f"- {key.replace('_', ' ').capitalize()}: {text} ({lv['type']}; {lv['method']})")
            out.append("")
    waiting = int((hold["recommended_action"] == "WAIT").sum())
    if waiting:
        out += ["", f"{waiting} holding(s) show WAIT because their financial statements have not been imported. "
                    "No opinion is given for them."]
    risks = hold[(hold["trend"] == "Downtrend") | (hold["weight_pct"] >= 10)]
    out += ["", "Risk alerts:", ""]
    out += [f"- {r.company_name}: " + ", ".join(filter(None, ["price downtrend" if r.trend == "Downtrend" else "",
            f"{r.weight_pct:.1f}% of the portfolio" if r.weight_pct >= 10 else ""])) for r in risks.itertuples()] or ["- None."]

    out += ["", "## 4. Financial updates", ""]
    loaded = hold["fundamentals_as_of"].notna().sum()
    out.append(f"Financial statements are loaded for {loaded} of {len(hold)} holdings. New results appear here "
               "after you import an updated company export.")

    out += ["", "## 5. Market-wide opportunities (price screening only)", ""]
    if sc is not None:
        held = set(hold["stock_id"])
        ok = sc[(sc["screening_status"] == "Screened") & ~sc["stock_id"].isin(held)]
        top = ok.sort_values("technical_score", ascending=False).head(10)[
            ["company_name", "close", "technical_score", "chg_6m_pct", "breakout_status"]]
        top.columns = ["Company", "Close", "Technical score", "6M return %", "Breakout status"]
        out += ["Highest technical scores outside the portfolio. No financial check has been done on these.", "", _table(top)]
        if "pattern" in ok:
            rb = ok[ok["pattern"] == "Rounding Bottom"].sort_values("rb_confidence", ascending=False).head(10)[
                ["company_name", "close", "rb_stage", "rb_neckline", "rb_confidence"]]
            rb.columns = ["Company", "Close", "Stage", "Neckline", "Confidence"]
            out += ["Rounding bottoms:", "", _table(rb)]
    lead = sec.dropna(subset=["momentum_score_of_45"]).head(5)[["sector_name", "classification", "ret_1m", "ret_3m", "momentum_score_of_45"]]
    lead.columns = ["Sector", "Classification", "1M %", "3M %", "Score / 45"]
    out += ["Leading sectors by momentum:", "", _table(lead)]

    out += ["## 6. Watch levels for the next session", ""]
    watch = []
    for r in hold.to_dict("records"):
        lv = decisions.levels(r)
        if lv:
            sup, inv = lv["support"]["value"], lv["technical_invalidation"]["value"]
            watch.append({"Holding": r["supplied_symbol"], "Close": r["close"], "Support": sup,
                          "Support method": lv["support"]["method"],
                          "Resistance (52W high)": lv.get("resistance", {}).get("value"),
                          "Technical invalidation": inv, "Invalidation method": lv["technical_invalidation"]["method"]})
    out += [_table(pd.DataFrame(watch)), "These are alert levels from moving averages, ATR and the 52-week range. "
            "They are not targets or guaranteed prices."]

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORT_DIR / f"{date}_post-market.md"
    path.write_text("\n".join(out), encoding="utf-8")
    return path


def pre_market() -> Path:
    """What can be said before the open from stored data. No overnight news feed is connected."""
    from . import decisions, review
    hold, _ = review.analyse()
    s = review.summary(hold)
    today = dt.date.today().isoformat()
    out = [f"# Pre-market note: {today}", "",
           f"Based on the last stored close ({s['price_dates'][-1]}). Overnight global markets, company announcements, "
           "order wins, results dates and corporate actions are NOT included: no feed for them is connected.", "",
           "## Levels to watch", ""]
    rows = []
    for r in hold.to_dict("records"):
        lv = decisions.levels(r)
        if lv:
            rows.append({"Holding": r["supplied_symbol"], "Last close": r["close"], "Support": lv["support"]["value"],
                         "Resistance (52W high)": lv.get("resistance", {}).get("value"),
                         "Technical invalidation": lv["technical_invalidation"]["value"], "Trend": r["trend"]})
    out += [_table(pd.DataFrame(rows)), "## Risks needing attention", ""]
    risky = hold[(hold["trend"] == "Downtrend") | (hold["rsi_14"] >= 75) | (hold["weight_pct"] >= 10)]
    out += [f"- {r.company_name}: " + ", ".join(filter(None, [
        "downtrend" if r.trend == "Downtrend" else "", f"RSI {r.rsi_14:.0f}" if r.rsi_14 >= 75 else "",
        f"{r.weight_pct:.1f}% of portfolio" if r.weight_pct >= 10 else ""])) for r in risky.itertuples()] or ["- None."]
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORT_DIR / f"{today}_pre-market.md"
    path.write_text("\n".join(out), encoding="utf-8")
    return path

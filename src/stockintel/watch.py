"""Ask the AI about any listed company, and the Keep on Eye list.

Ask: find the company in the market scan, give the AI its stored price facts and let it research the
business on the web. For a company you own the answer is buy more / hold / book partial profit /
reduce / exit; for one you do not own it is buy / buy on dips / keep on eye / avoid.

Keep on Eye: the app has no financial statements for the whole market, so it cannot rank every
stock on valuation by itself. It works in two steps:
1. Timing shortlist from the market scan (fixed rules on trend, crossovers, patterns and volume).
2. The AI researches each shortlisted company on the web: growth, valuation, order book, risks,
   and whether there is a multibagger case.
The result is a list of candidates to research further. Nothing in it is a forecast or a promise.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from . import ai
from .research import RESEARCH_DIR, _clean

ASK_DIR = RESEARCH_DIR / "ask"
EYE_FILE = RESEARCH_DIR / "keep_on_eye.json"
SCAN_FACTS = ["company_name", "nse_symbol", "bse_code", "industry", "close", "price_date", "chg_1m_pct", "chg_3m_pct",
              "chg_6m_pct", "chg_1y_pct", "dma_50", "dma_200", "rsi_14", "high_52w", "low_52w", "trend", "ma_cross",
              "volume_signal", "technical_score", "pattern", "pattern_status", "breakout_status", "liquidity_status",
              "median_turnover_cr", "screening_status"]
MAX_ABOVE_50DMA_PCT = 12.0
MAX_RSI = 75.0
MIN_TIMING_POINTS = 3
REUSE_DAYS = 3
PER_INDUSTRY = 2
VERDICT_ORDER = {"BUY": 0, "BUY ON DIPS": 1, "KEEP ON EYE": 2, "AVOID": 3}
POTENTIAL_ORDER = {"High": 0, "Medium": 1, "Low": 2, "Not enough evidence": 3}
VALUATION_ORDER = {"Cheap": 0, "Fair": 1, "Expensive": 2, "Not found": 3}


def _scan() -> pd.DataFrame:
    from . import indices, scan
    s = scan.latest()
    if s is None or not len(s):
        raise RuntimeError("No market scan stored yet. Run: python -m stockintel market-scan")
    industry = indices.load_industry()
    s = s.copy()
    s["industry"] = s["isin"].map(industry.drop_duplicates("isin").set_index("isin")["industry"]) if len(industry) else None
    return s


def key_of(row: dict) -> str:
    sym = row.get("nse_symbol")
    if isinstance(sym, str) and sym:
        return sym
    code = row.get("bse_code")
    return f"BSE{int(code) if isinstance(code, float) and code == code else code}"


def find_company(query: str, s: pd.DataFrame | None = None, limit: int = 10) -> pd.DataFrame:
    """Companies matching a symbol, BSE code or words of the name; exact symbol first, most traded first."""
    s = _scan() if s is None else s
    q = " ".join(str(query or "").upper().split())
    if not q:
        return s.iloc[0:0]
    sym = s["nse_symbol"].fillna("").astype(str).str.upper()
    exact = s[(sym == q) | (s["bse_code"].astype(str).str.replace(r"\.0$", "", regex=True) == q)]
    if len(exact):
        return exact.head(limit)
    name = s["company_name"].fillna("").astype(str).str.upper()
    words = [w for w in re.split(r"[^A-Z0-9&]+", q) if w and w not in ("LTD", "LIMITED", "THE")]
    hit = pd.Series(True, index=s.index)
    for w in words:
        hit &= name.str.contains(re.escape(w)) | sym.str.contains(re.escape(w))
    out = s[hit] if words else s.iloc[0:0]
    return out.sort_values("median_turnover_cr", ascending=False, na_position="last").head(limit)


def save(result: dict, base: Path | None = None) -> Path:
    base = base or ASK_DIR
    base.mkdir(parents=True, exist_ok=True)
    path = base / f"{re.sub(r'[^A-Za-z0-9_-]', '_', result['symbol'])}.json"
    path.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    return path


def load_all(base: Path | None = None) -> dict:
    base = base or ASK_DIR
    out = {}
    for f in sorted(base.glob("*.json")) if base.exists() else []:
        r = json.loads(f.read_text(encoding="utf-8"))
        if r.get("status") == "ok":
            out[r["symbol"]] = r
    return out


def research_row(row: dict, question: str | None = None, holdings: pd.DataFrame | None = None) -> dict:
    """AI research on one scan row. A failed answer is returned but never saved."""
    if holdings is None:
        from . import review
        holdings, _ = review.analyse()
    mine = holdings[holdings["isin"] == row.get("isin")]
    owned = len(mine) > 0
    if owned:
        h = mine.iloc[0].to_dict()
        facts = _clean({k: h.get(k) for k in ai.FACT_KEYS})
        facts["rule_based_action_from_price"] = h.get("recommended_action")
        symbol = h["supplied_symbol"]
    else:
        facts = _clean({k: row.get(k) for k in SCAN_FACTS})
        symbol = key_of(row)
    if not owned and row.get("screening_status") != "Screened":
        facts["warning"] = f"The app did not score this stock: {row.get('screening_status')}. Treat the price facts with care."
    base = {"symbol": symbol, "company_name": row.get("company_name"), "stock_id": row.get("stock_id"),
            "isin": row.get("isin"), "industry": row.get("industry"), "reviewed_on": dt.date.today().isoformat(),
            "price_date": row.get("price_date"), "close_at_review": facts.get("close"),
            "technical_score": facts.get("technical_score"), "trend": facts.get("trend"),
            "screening_status": row.get("screening_status")}
    result = ai.research(facts, _clean(base), owned=owned, question=question)
    if result["status"] == "ok":
        save(result)
        if owned and not question:
            ai.save(result)
    return result


def ask(query: str, question: str | None = None) -> dict:
    """Ask about one company by symbol, BSE code or name. Returns the review, or a status that says why not."""
    matches = find_company(query)
    if not len(matches):
        return {"status": f"Failed: no listed company matches '{query}'. Try the NSE symbol or part of the name."}
    return research_row(matches.iloc[0].to_dict(), question)


# ---- Keep on Eye --------------------------------------------------------------------------------

def timing_reasons(r: dict) -> list[tuple[int, str]]:
    """Points and plain reasons why the chart timing looks constructive. Empty when it does not."""
    out = []
    if r.get("recent_golden_cross") == True:
        out.append((3, "golden cross in the last 30 trading days"))
    elif r.get("approaching_golden_cross") == True:
        out.append((2, "50-day average close to crossing above the 200-day"))
    if r.get("pattern_status") == "Near Breakout":
        out.append((3, f"{r.get('pattern')} near breakout"))
    elif r.get("pattern_status") == "Breakout":
        out.append((2, f"{r.get('pattern')} breakout"))
    if r.get("rb_stage") in ("Breakout Confirmed", "Retest"):
        out.append((3, f"rounding bottom: {str(r['rb_stage']).lower()}"))
    if r.get("volume_bias") == "Buying":
        out.append((1, "more volume on up days than down days"))
    if r.get("breakout_status") in ("Within 5% of 52W high", "At 52W high", "New 52W high on volume"):
        out.append((1, str(r["breakout_status"]).lower()))
    return out


def shortlist(s: pd.DataFrame | None = None, held_isins: set | None = None, n: int = 12) -> pd.DataFrame:
    """Timing shortlist from the market scan: liquid, in an uptrend, a fresh constructive signal, not stretched."""
    s = _scan() if s is None else s
    held_isins = held_isins or set()
    ok = s[(s["screening_status"] == "Screened") & s["liquidity_status"].isin(["Liquid", "Moderate"])
           & s["trend"].isin(["Uptrend", "Above 200 DMA, mixed"]) & ~s["isin"].isin(held_isins)
           & s["close"].notna() & s["dma_50"].notna() & s["technical_score"].notna()].copy()
    ok["above_50dma_pct"] = (ok["close"] / ok["dma_50"] - 1) * 100
    ok = ok[(ok["above_50dma_pct"] <= MAX_ABOVE_50DMA_PCT) & (ok["rsi_14"].fillna(50) < MAX_RSI)]
    reasons = [timing_reasons(r) for r in ok.to_dict("records")]
    ok["timing_points"] = [sum(p for p, _ in x) for x in reasons]
    ok["timing_reasons"] = ["; ".join(t for _, t in x) for x in reasons]
    ok = ok[ok["timing_points"] >= MIN_TIMING_POINTS].sort_values(
        ["timing_points", "technical_score"], ascending=False)
    picked, per = [], {}
    for i, r in ok.iterrows():
        ind = r["industry"] if isinstance(r["industry"], str) else None
        if ind and per.get(ind, 0) >= PER_INDUSTRY:
            continue
        per[ind] = per.get(ind, 0) + 1 if ind else 0
        picked.append(i)
        if len(picked) >= n:
            break
    return ok.loc[picked]


CRITERIA = (f"Step 1, timing (fixed rules on the market scan): liquid stock, price above its 200-day average, not more "
            f"than {MAX_ABOVE_50DMA_PCT:.0f}% above its 50-day average, RSI under {MAX_RSI:.0f}, and at least "
            f"{MIN_TIMING_POINTS} timing points from a recent or approaching golden cross, a chart pattern at or near "
            f"breakout, a rounding-bottom breakout, buying volume or nearness to the 52-week high; at most "
            f"{PER_INDUSTRY} per industry; stocks you already own are left out. Step 2: the AI researches each one on "
            "the web for growth, valuation, order book and risks. The app has no financial statements for the whole "
            "market, so companies outside the shortlist were not checked on valuation.")


def build_keep_on_eye(n: int = 12, workers: int = 4, progress=None) -> dict:
    from . import review
    holdings, _ = review.analyse()
    s = _scan()
    short = shortlist(s, set(holdings["isin"].dropna()), n)
    rows = short.to_dict("records")

    saved = load_all()
    fresh_from = (dt.date.today() - dt.timedelta(days=REUSE_DAYS)).isoformat()

    def work(row):
        have = saved.get(key_of(row))
        if have and not have.get("owned") and have.get("reviewed_on", "") >= fresh_from:
            res = have                                    # researched in the last few days: not paid for twice
        else:
            res = research_row(row, None, holdings)
        if progress:
            progress(res)
        return res

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        results = list(pool.map(work, rows))
    entries = [{"symbol": key_of(r), "company_name": r.get("company_name"), "industry": r.get("industry"),
                "timing_points": int(r["timing_points"]), "timing_reasons": r["timing_reasons"],
                "technical_score": r.get("technical_score"), "close": r.get("close"), "researched": res["status"] == "ok",
                "status": res["status"]} for r, res in zip(rows, results)]
    out = _clean({"built_on": dt.date.today().isoformat(), "scan_date": str(s["scan_date"].iloc[0]),
                  "criteria": CRITERIA, "shortlisted": len(rows), "researched": sum(e["researched"] for e in entries),
                  "entries": entries})
    if out["researched"]:
        EYE_FILE.parent.mkdir(parents=True, exist_ok=True)
        EYE_FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    return out


def keep_on_eye_table(eye: dict | None = None, answers: dict | None = None) -> pd.DataFrame:
    """The stored list, best first: verdict, then multibagger potential, then valuation, then timing."""
    if eye is None:
        eye = json.loads(EYE_FILE.read_text(encoding="utf-8")) if EYE_FILE.exists() else None
    if not eye:
        return pd.DataFrame()
    answers = load_all() if answers is None else answers
    rows = []
    for e in eye["entries"]:
        a = answers.get(e["symbol"])
        if not a:
            continue
        val, case, f = a.get("valuation") or {}, a.get("multibagger_case") or {}, a.get("final_view") or {}
        rows.append({"symbol": e["symbol"], "company_name": e["company_name"], "industry": e.get("industry"),
                     "verdict": a["action"], "confidence": a["confidence"],
                     "multibagger_potential": case.get("potential") or "Not enough evidence",
                     "valuation": val.get("view") or "Not found", "valuation_detail": val.get("detail"),
                     "valuation_source_url": val.get("source_url"), "timing": e["timing_reasons"],
                     "timing_points": e["timing_points"], "technical_score": e.get("technical_score"),
                     "close": e.get("close"), "conclusion": f.get("conclusion") or a.get("summary"),
                     "future_growth": f.get("future_growth"), "order_book": f.get("order_book"),
                     "multibagger_why": case.get("why"), "reviewed_on": a.get("reviewed_on")})
    t = pd.DataFrame(rows)
    if not len(t):
        return t
    t["_v"], t["_p"], t["_c"] = t["verdict"].map(VERDICT_ORDER), t["multibagger_potential"].map(POTENTIAL_ORDER), \
        t["valuation"].map(VALUATION_ORDER)
    t = t.sort_values(["_v", "_p", "_c", "timing_points", "technical_score"],
                      ascending=[True, True, True, False, False]).drop(columns=["_v", "_p", "_c"]).reset_index(drop=True)
    t.insert(0, "rank", range(1, len(t) + 1))
    return t

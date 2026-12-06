"""Level 1 market-wide scan: technicals, liquidity and patterns for every eligible NSE/BSE equity.

This is automated screening on prices only. It is not company research, and it uses no
financial statements (fundamentals are not loaded yet), so there is no fundamental score.
"""
from __future__ import annotations

import datetime as dt
import time
from pathlib import Path

import pandas as pd

from . import patterns, prices, signals, technicals, universe

ROOT = Path(__file__).resolve().parents[2]
SCAN_DIR = ROOT / "data" / "scans"
HISTORY_FILE = SCAN_DIR / "scan_history.csv"
NSE_MAIN_SERIES = ["EQ", "BE", "BZ", "SM", "ST", "SZ"]
MIN_HISTORY_DAYS = 200
MIN_TURNOVER_CR = 1.0       # median daily turnover over 20 days, in Rs crore


def eligible(u: pd.DataFrame) -> pd.DataFrame:
    """Ordinary equity shares only (drops funds, ETFs, rights, debt, partly paid).

    ISIN layout: IN + E (company) + 4-character issuer + 2-digit security type (01 = equity) + serial + check.
    """
    return u[u["isin"].str.match(r"^INE.{4}01")].copy()


def technical_score(s: dict) -> tuple[float, dict]:
    """0-100, from price data only. Missing inputs score zero. Relative strength is added by run()."""
    c, d50, d200 = s.get("close"), s.get("dma_50"), s.get("dma_200")
    parts = {"trend": 0.0, "momentum": 0.0, "near_high": 0.0, "volume": 0.0, "trend_strength": 0.0}
    if c is not None and d200 is not None and c > d200:
        parts["trend"] += 10
    if c is not None and d50 is not None and c > d50:
        parts["trend"] += 10
    if d50 is not None and d200 is not None and d50 > d200:
        parts["trend"] += 10
    rsi = s.get("rsi_14")
    if rsi is not None:
        parts["momentum"] += 10 if 50 <= rsi <= 70 else 5 if 70 < rsi <= 80 else 4 if 40 <= rsi < 50 else 0
    if s.get("macd") is not None and s.get("macd_signal") is not None and s["macd"] > s["macd_signal"]:
        parts["momentum"] += 5
    hi = s.get("high_52w")
    if c is not None and hi:
        near = c / hi
        parts["near_high"] = 15 if near >= 0.95 else 10 if near >= 0.85 else 5 if near >= 0.75 else 0
    vr, day = s.get("volume_ratio"), s.get("chg_1d_pct")
    if vr is not None:
        parts["volume"] = 10 if vr >= 1.5 and (day or 0) > 0 else 5 if vr >= 1 else 0
    if s.get("adx_14") is not None and s["adx_14"] >= 25:
        parts["trend_strength"] = 5
    return sum(parts.values()), parts


def liquidity_status(turnover_cr: float | None) -> str:
    if turnover_cr is None or pd.isna(turnover_cr):
        return "Unknown"
    return "Liquid" if turnover_cr >= 5 else "Moderate" if turnover_cr >= MIN_TURNOVER_CR else "Illiquid"


def scan_instrument(one: pd.DataFrame) -> dict:
    """Scan one instrument's raw daily history."""
    turnover_cr = float(one.sort_values("date")["turnover"].tail(20).median()) / 1e7
    row = {"history_days": len(one), "median_turnover_cr": turnover_cr,
           "liquidity_status": liquidity_status(turnover_cr)}
    if len(one) < MIN_HISTORY_DAYS:
        row["screening_status"] = "Insufficient history"
        row["price_date"], row["close"] = one["date"].max(), float(one.sort_values("date")["close"].iloc[-1])
        return row
    adjusted = prices.adjust_for_corporate_actions(one)
    snap = technicals.snapshot(adjusted)
    row.update(snap)
    row["trend"] = technicals.trend_label(snap)
    row.update(signals.analyse(adjusted))
    row["adjustments_applied"] = int(adjusted["adj_event"].sum())
    row["unexplained_price_jumps"] = int(adjusted["adj_suspect"].sum())   # indicators may be distorted if > 0
    score, parts = technical_score(snap)
    row["score_ex_rs"] = score
    row.update({f"score_{k}": v for k, v in parts.items()})
    rb = patterns.rounding_bottom(adjusted) if row["liquidity_status"] != "Illiquid" else None
    others = patterns.detect_all(adjusted) if row["liquidity_status"] != "Illiquid" else []
    if others:
        row["other_patterns"] = "; ".join(f"{p['pattern']} ({p['status']})" for p in others)
        row["pattern"] = others[0]["pattern"]
        row["pattern_status"], row["pattern_level"] = others[0]["status"], others[0]["level"]
        row["pattern_confidence"] = others[0]["confidence"]
    if rb:                                           # the rounding bottom takes precedence as the headline
        row.update({f"rb_{k}": v for k, v in rb.items() if k != "pattern"})
        row["pattern"] = "Rounding Bottom"
    hi = snap.get("high_52w")
    row["breakout_status"] = (
        "New 52W high on volume" if hi and snap["close"] >= hi * 0.999 and (snap.get("volume_ratio") or 0) >= 1.5
        else "At 52W high" if hi and snap["close"] >= hi * 0.999
        else "Within 5% of 52W high" if hi and snap["close"] >= hi * 0.95 else "None")
    row["screening_status"] = "Illiquid" if row["liquidity_status"] == "Illiquid" else "Screened"
    if row["screening_status"] == "Screened" and bool(adjusted["adj_suspect"].tail(260).any()):
        # A jump too large for ordinary trading that could not be explained as a split or bonus.
        # Averages, returns and patterns would be distorted, so the stock is not scored.
        row["screening_status"] = "Price data needs checking"
        for key in [k for k in row if k.startswith(("pattern", "rb_", "other_patterns"))]:
            row.pop(key)
    return row


def run(progress=None) -> tuple[pd.DataFrame, dict]:
    started = time.time()
    u = eligible(universe.load())
    allp = prices.load()
    latest_date = allp["date"].max()
    nse = allp[(allp["exchange"] == "NSE") & allp["series"].isin(NSE_MAIN_SERIES)]
    nse = prices._one_row_per_day(nse, ["symbol", "date"])
    nse_groups = {k: g for k, g in nse.groupby("symbol")}
    bse = prices._one_row_per_day(allp[allp["exchange"] == "BSE"], ["isin", "date"])
    bse_groups = {k: g for k, g in bse.groupby("isin")}
    rows = []
    for n, r in enumerate(u.itertuples(index=False)):
        one = nse_groups.get(r.nse_symbol) if isinstance(r.nse_symbol, str) else None
        exchange = "NSE"
        if one is None:
            one, exchange = bse_groups.get(r.isin), "BSE"
        base = {"stock_id": r.stock_id, "isin": r.isin, "company_name": r.company_name,
                "nse_symbol": r.nse_symbol, "bse_code": r.bse_code, "sme_flag": r.sme_flag,
                "price_exchange": exchange}
        if one is None or one["date"].max() < latest_date:
            base["screening_status"] = "No current price" if one is not None else "No price data"
        else:
            base.update(scan_instrument(one))
        rows.append(base)
        if progress and n % 500 == 0:
            progress(n, len(u))
    df = pd.DataFrame(rows)
    screened = df["screening_status"] == "Screened"
    # Relative strength (25 points): percentile of 6-month return among screened, liquid stocks.
    df["rs_percentile"] = df.loc[screened, "chg_6m_pct"].rank(pct=True) * 100
    df["score_relative_strength"] = (df["rs_percentile"] / 100 * 25).round(1)
    df["technical_score"] = (df["score_ex_rs"] + df["score_relative_strength"].fillna(0)).where(screened)
    df["scan_date"] = latest_date
    stats = {
        "scan_date": latest_date, "eligible": len(u), "screened": int(screened.sum()),
        "insufficient_history": int((df["screening_status"] == "Insufficient history").sum()),
        "illiquid": int((df["screening_status"] == "Illiquid").sum()),
        "no_price": int(df["screening_status"].isin(["No current price", "No price data"]).sum()),
        "rounding_bottoms": int((df.get("pattern") == "Rounding Bottom").sum()) if "pattern" in df else 0,
        "duration_s": round(time.time() - started, 1),
    }
    return df, stats


def save(df: pd.DataFrame, stats: dict, base: Path = SCAN_DIR) -> Path:
    base.mkdir(parents=True, exist_ok=True)
    path = base / f"{stats['scan_date']}.parquet"
    df.to_parquet(path, index=False, compression="zstd")
    entry = pd.DataFrame([{
        "scan_id": f"SCAN-{stats['scan_date']}-{dt.datetime.now():%H%M%S}", "scan_date": stats["scan_date"],
        "run_at": dt.datetime.now().isoformat(timespec="seconds"), "scanner_name": "Level 1 technical scan",
        "exchange": "NSE+BSE", "total_eligible": stats["eligible"], "screened": stats["screened"],
        "insufficient_history": stats["insufficient_history"], "illiquid": stats["illiquid"],
        "no_price": stats["no_price"], "rounding_bottoms": stats["rounding_bottoms"],
        "duration_s": stats["duration_s"], "scan_status": "Completed",
    }])
    history = base / "scan_history.csv"
    entry.to_csv(history, mode="a", index=False, header=not history.exists())
    return path


def latest(base: Path = SCAN_DIR) -> pd.DataFrame | None:
    files = sorted(base.glob("*.parquet"))
    return pd.read_parquet(files[-1]) if files else None

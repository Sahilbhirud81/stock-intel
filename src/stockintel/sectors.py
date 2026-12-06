"""Sector momentum from official NSE sector index closes, with breadth from index constituents.

Only the price-based parts of the 100-point sector score can be computed from free data:
price momentum (20), relative strength (15) and market breadth (10). Earnings growth,
long-term industry growth, government support and valuation (55 points) are NOT scored
and count as zero, so the score here is out of 45 and is labelled that way.
"""
from __future__ import annotations

import pandas as pd

from . import technicals

BENCHMARKS = ("Nifty 50", "Nifty 500")
# sector -> (NSE index, NSE industry name used for breadth or None)
SECTORS = {
    "Defence": ("Nifty India Defence", None),
    "Railway (PSU)": ("Nifty India Railways PSU", None),
    "Infrastructure": ("Nifty Infrastructure", None),
    "Construction": ("Nifty Construction", "Construction"),
    "Power": ("Nifty Power", "Power"),
    "Energy": ("Nifty Energy", None),
    "Oil & Gas": ("Nifty Oil & Gas", "Oil Gas & Consumable Fuels"),
    "EV & New Age Automotive": ("Nifty EV & New Age Automotive", None),
    "Capital Goods": ("Nifty Capital Goods", "Capital Goods"),
    "Manufacturing": ("Nifty India Manufacturing", None),
    "Automobiles & Auto Ancillaries": ("Nifty Auto", "Automobile and Auto Components"),
    "Banking": ("Nifty Bank", None),
    "PSU Banks": ("Nifty PSU Bank", None),
    "Private Banks": ("Nifty Private Bank", None),
    "NBFC": ("Nifty NBFC", None),
    "Insurance": ("Nifty Insurance", None),
    "Financial Services": ("Nifty Financial Services", "Financial Services"),
    "Capital Markets": ("Nifty Capital Markets", None),
    "IT": ("Nifty IT", "Information Technology"),
    "AI & Technology": ("Nifty AI Catalysts", None),
    "Digital": ("Nifty India Digital", None),
    "Telecom": ("Nifty Telecommunications", "Telecommunication"),
    "Pharmaceuticals": ("Nifty Pharma", None),
    "Healthcare": ("Nifty Healthcare Index", "Healthcare"),
    "Hospitals": ("Nifty Hospitals", None),
    "Chemicals": ("Nifty Chemicals", "Chemicals"),
    "Metals & Mining": ("Nifty Metal", "Metals & Mining"),
    "Cement": ("Nifty Cement", "Construction Materials"),
    "Real Estate": ("Nifty Realty", "Realty"),
    "FMCG": ("Nifty FMCG", "Fast Moving Consumer Goods"),
    "Consumer Durables": ("Nifty Consumer Durables", "Consumer Durables"),
    "Consumer Services": ("Nifty Consumer Services", "Consumer Services"),
    "Retail": ("Nifty Retail", None),
    "Logistics": ("Nifty Transportation & Logistics", None),
    "Media": ("Nifty Media", "Media Entertainment & Publication"),
    "Sugar & Ethanol": ("Nifty Sugar & Ethanol", None),
    "Tourism": ("Nifty India Tourism", None),
    "Public Sector Enterprises": ("Nifty PSE", None),
}
NOT_TRACKED = ["Solar", "Battery Manufacturing", "Semiconductor", "Electronics Manufacturing",
               "Specialty Chemicals", "Mining", "Textiles", "Agriculture", "Food Processing",
               "Ports and Shipping", "Aerospace", "Data Centres", "Renewable Energy"]
PERIODS = {"ret_1w": 5, "ret_1m": 21, "ret_3m": 63, "ret_6m": 126, "ret_1y": 250}


def _returns(close: pd.Series) -> dict:
    return {k: (close.iloc[-1] / close.iloc[-1 - n] - 1) * 100 if len(close) > n else None
            for k, n in PERIODS.items()}


def classify(close, d50, d200, rs_3m, ret_1m) -> str:
    if d50 is None or pd.isna(d50):
        return "Insufficient history"
    if d200 is None or pd.isna(d200):
        return "Improving" if close > d50 and (ret_1m or 0) > 0 else "Weakening" if close < d50 else "Neutral"
    if close > d50 > d200 and (rs_3m or 0) > 0 and (ret_1m or 0) > 0:
        return "Strong Momentum"
    if close < d50 < d200:
        return "Downtrend"
    if close > d50 and (ret_1m or 0) > 0:
        return "Improving"
    if close < d50:
        return "Weakening"
    return "Neutral"


def breadth(scan: pd.DataFrame, industry: pd.DataFrame) -> pd.DataFrame:
    """Per NSE industry: share of constituents above their 200 DMA, advancers, decliners, 52W highs."""
    m = industry.merge(scan, on="isin", how="left")
    m = m[m["close"].notna() & m["dma_200"].notna()]
    g = m.groupby("industry")
    return pd.DataFrame({
        "constituents": g.size(),
        "breadth_pct": g.apply(lambda x: (x["close"] > x["dma_200"]).mean() * 100, include_groups=False),
        "advancing": g.apply(lambda x: int((x["chg_1d_pct"] > 0).sum()), include_groups=False),
        "declining": g.apply(lambda x: int((x["chg_1d_pct"] < 0).sum()), include_groups=False),
        "new_52w_highs": g.apply(lambda x: int((x["close"] >= x["high_52w"] * 0.999).sum()), include_groups=False),
    }).reset_index()


def analyse(index_df: pd.DataFrame, breadth_df: pd.DataFrame | None = None) -> pd.DataFrame:
    series = {name: g.sort_values("date") for name, g in index_df.groupby("index_name")}
    bench = {b: _returns(series[b]["close"].reset_index(drop=True)) for b in BENCHMARKS if b in series}
    by_industry = breadth_df.set_index("industry") if breadth_df is not None and len(breadth_df) else None
    rows = []
    for n, (sector, (index_name, industry)) in enumerate(SECTORS.items(), start=1):
        row = {"sector_id": f"SEC{n:03d}", "sector_name": sector, "sector_index": index_name, "industry": industry}
        g = series.get(index_name)
        if g is None or len(g) < 22:
            row["classification"] = "No index data"
            rows.append(row)
            continue
        close = g["close"].reset_index(drop=True)
        r = _returns(close)
        d50, d200 = technicals.sma(close, 50).iloc[-1], technicals.sma(close, 200).iloc[-1]
        row.update(r)
        row.update({"index_value": close.iloc[-1], "as_of": g["date"].iloc[-1], "history_days": len(close),
                    "dma_50": d50, "dma_200": d200, "pe": g["pe"].iloc[-1], "pb": g["pb"].iloc[-1]})
        for b, label in (("Nifty 50", "n50"), ("Nifty 500", "n500")):
            for p in ("ret_1m", "ret_3m", "ret_6m"):
                mine, theirs = r.get(p), bench.get(b, {}).get(p)
                row[f"rs_{label}_{p[4:]}"] = ((1 + mine / 100) / (1 + theirs / 100) - 1) * 100 \
                    if mine is not None and theirs is not None else None
        if by_industry is not None and industry in by_industry.index:
            row.update(by_industry.loc[industry].to_dict())
        row["classification"] = classify(close.iloc[-1], d50, d200, row.get("rs_n500_3m"), r.get("ret_1m"))
        rows.append(row)
    df = pd.DataFrame(rows)
    have = df["index_value"].notna()
    momentum = df.loc[have, ["ret_1m", "ret_3m", "ret_6m"]].rank(pct=True).mean(axis=1, skipna=False)
    df["score_momentum_20"] = (momentum * 20).round(1)
    df["score_rs_15"] = (df.loc[have, "rs_n500_3m"].rank(pct=True) * 15).round(1)
    df["score_breadth_10"] = (df["breadth_pct"] / 10).round(1) if "breadth_pct" in df else None
    parts = df[["score_momentum_20", "score_rs_15", "score_breadth_10"]]
    df["momentum_score_of_45"] = parts.fillna(0).sum(axis=1).where(have)      # missing parts score zero
    df["score_parts_available"] = parts.notna().sum(axis=1)
    df["sector_rank"] = df["momentum_score_of_45"].rank(ascending=False, method="min")
    return df.sort_values("momentum_score_of_45", ascending=False, na_position="last").reset_index(drop=True)

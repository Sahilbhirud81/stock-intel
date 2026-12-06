"""Portfolio review: holdings joined with verified identity, latest stored price and technicals.

Prices here are exchange closing prices from the stored daily files, each stamped with its date.
Research actions (BUY / HOLD / EXIT) are not produced yet; that needs fundamentals (stage 2 and 3).
"""
from __future__ import annotations

import pandas as pd

from . import portfolio, prices, signals, technicals, universe

ACTION_PLACEHOLDER = "Not yet assessed"
SECTOR_FILE = portfolio.DATA_DIR / "holdings_sector.csv"


def load_sectors() -> dict:
    """symbol -> (sector, business). Assigned by hand from each company's main business."""
    if not SECTOR_FILE.exists():
        return {}
    t = pd.read_csv(SECTOR_FILE, dtype=str)
    return {r.supplied_symbol: (r.sector, r.business) for r in t.itertuples()}


def build() -> pd.DataFrame:
    holdings = portfolio.current_holdings()
    ident = pd.read_csv(universe.IDENTITY_FILE, dtype=str)
    unknown = [h.supplied_symbol for h in holdings if h.supplied_symbol not in set(ident["supplied_symbol"])]
    if unknown:                                   # a newly bought stock: verify it against the universe
        ident = pd.concat([ident, universe.resolve(unknown, universe.load()).astype(str).replace("nan", None)],
                          ignore_index=True)
        ident.to_csv(universe.IDENTITY_FILE, index=False)
    ident = ident.set_index("supplied_symbol")
    isins = [i for i in ident["isin"].dropna()]
    history = prices.load(isins, nse_symbols=[s for s in ident["nse_symbol"].dropna()])
    rows = []
    for h in holdings:
        idn = ident.loc[h.supplied_symbol]
        row = {"supplied_symbol": h.supplied_symbol, "stock_id": idn.get("stock_id"),
               "company_name": idn.get("company_name"), "nse_symbol": idn.get("nse_symbol"),
               "bse_code": idn.get("bse_code"), "isin": idn.get("isin"),
               "quantity": h.quantity, "average_cost": float(h.average_cost),
               "invested": float(h.invested)}
        one = prices.history_for(history, idn.get("isin"), idn.get("nse_symbol"))
        if one.empty:
            row.update({"price_status": "No stored price", "trend": "Insufficient history"})
        else:
            adjusted = prices.adjust_for_corporate_actions(one)
            snap = technicals.snapshot(adjusted)
            row.update(snap)
            row["price_exchange"] = one["exchange"].iloc[-1]
            row["price_status"] = "Exchange close"
            row["adjustments_applied"] = int(adjusted["adj_event"].sum())
            row["market_value"] = h.quantity * snap["close"]
            row["unrealized_pl"] = row["market_value"] - row["invested"]
            row["unrealized_return_pct"] = row["unrealized_pl"] / row["invested"] * 100
            row["trend"] = technicals.trend_label(snap)
            row.update(signals.analyse(adjusted))
        row["recommended_action"] = ACTION_PLACEHOLDER
        rows.append(row)
    df = pd.DataFrame(rows)
    if "market_value" in df:
        df["weight_pct"] = df["market_value"] / df["market_value"].sum() * 100
    return df


ACTION_LOG = portfolio.DATA_DIR / "action_log.csv"


def analyse(df: pd.DataFrame | None = None) -> tuple[pd.DataFrame, dict]:
    """Review plus fundamentals, scores and the rule-based research action for every holding.

    Returns the table and, per stock_id, the detail (metrics, red flags, score parts, decision).
    """
    from . import config, decisions, fundamentals, indices, scan, sectors
    df = build() if df is None else df.copy()
    cfg = config.load()
    annual, quarterly = fundamentals.load()
    scan_df = scan.latest()
    tech_scores = scan_df.set_index("stock_id")["technical_score"].to_dict() if scan_df is not None else {}
    industry = indices.load_industry().set_index("isin")["industry"].to_dict() if indices.INDUSTRY_FILE.exists() else {}
    sector_scores = {}
    if scan_df is not None and indices.INDUSTRY_FILE.exists():
        sec = sectors.analyse(indices.load(), sectors.breadth(scan_df, indices.load_industry()))
        sector_scores = sec.dropna(subset=["industry"]).set_index("industry")["momentum_score_of_45"].to_dict()
    detail, extra = {}, []
    sector_of = load_sectors()
    for row in df.to_dict("records"):
        sid = row["stock_id"]
        ind = industry.get(row["isin"])
        sector, business = sector_of.get(row["supplied_symbol"], (ind or "Not classified", None))
        a = annual[annual["stock_id"] == sid] if len(annual) else annual
        q = quarterly[quarterly["stock_id"] == sid] if len(quarterly) else quarterly
        m = flags = sc = None
        if len(a) >= 2:
            fin = ind == "Financial Services"
            m = fundamentals.metrics(a, q, fin)
            flags = fundamentals.red_flags(a, fin)
            sc = fundamentals.score(m, flags, tech_scores.get(sid), sector_scores.get(ind), row.get("close"))
        d = decisions.decide(row, m, flags or [], sc, row.get("weight_pct"), cfg["maximum_stock_allocation_pct"])
        detail[sid] = {"metrics": m, "red_flags": flags, "score": sc, "decision": d, "industry": ind}
        extra.append({
            "industry": ind, "sector": sector, "business": business, "action_basis": d.get("basis"),
            "technical_score": tech_scores.get(sid),
            "fundamental_score": sc["fundamental_score"] if sc else None,
            "overall_score": sc["overall_score"] if sc else None,
            "red_flag_count": len(flags) if flags is not None else None,
            "fundamentals_as_of": m.get("latest_quarter", m["latest_fy"]) if m else None,
            "recommended_action": d["action"], "action_reason": " ".join(d["reasons"]),
        })
    out = pd.concat([df.drop(columns=["recommended_action"]).reset_index(drop=True), pd.DataFrame(extra)], axis=1)
    return out, detail


def log_actions(df: pd.DataFrame, path=None) -> int:
    """Append a row to the action log whenever a holding's research action changes. Never marks
    anything as executed: user_executed stays blank until the user fills it in."""
    path = path or ACTION_LOG
    old = pd.read_csv(path, dtype=str) if path.exists() else pd.DataFrame()
    last = old.groupby("stock_id")["action_type"].last().to_dict() if len(old) else {}
    today = df["price_date"].dropna().max()
    new = [{"action_id": f"ACT-{today}-{r['supplied_symbol']}", "date": today, "stock_id": r["stock_id"],
            "company_name": r["company_name"], "action_type": r["recommended_action"],
            "existing_quantity": r["quantity"], "reason": r["action_reason"],
            "previous_action": last.get(r["stock_id"], ""), "review_status": "Open", "user_executed": "",
            "actual_execution_price": "", "outcome": ""}
           for r in df.to_dict("records") if last.get(r["stock_id"]) != r["recommended_action"]]
    if new:
        pd.concat([old, pd.DataFrame(new)], ignore_index=True).to_csv(path, index=False)
    return len(new)


def summary(df: pd.DataFrame) -> dict:
    priced = df[df["price_status"] == "Exchange close"]
    invested, value = df["invested"].sum(), priced["market_value"].sum()
    top = priced.sort_values("weight_pct", ascending=False)
    return {
        "holdings": len(df), "priced": len(priced),
        "price_dates": sorted(priced["price_date"].unique().tolist()),
        "invested": invested, "market_value": value, "unrealized_pl": value - priced["invested"].sum(),
        "return_pct": (value / priced["invested"].sum() - 1) * 100 if len(priced) else None,
        "day_pl": (priced["market_value"] * (1 - 1 / (1 + priced["chg_1d_pct"] / 100))).sum(),
        "top5_weight_pct": top["weight_pct"].head(5).sum(),
        "top10_weight_pct": top["weight_pct"].head(10).sum(),
    }

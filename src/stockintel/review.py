"""Portfolio review: holdings joined with verified identity, latest stored price and technicals.

Prices here are exchange closing prices from the stored daily files, each stamped with its date.
Research actions (BUY / HOLD / EXIT) are not produced yet; that needs fundamentals (stage 2 and 3).
"""
from __future__ import annotations

import pandas as pd

from . import portfolio, prices, technicals, universe

ACTION_PLACEHOLDER = "Not yet assessed"


def build() -> pd.DataFrame:
    holdings = portfolio.load_holdings()
    ident = pd.read_csv(universe.IDENTITY_FILE, dtype=str).set_index("supplied_symbol")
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
        row["recommended_action"] = ACTION_PLACEHOLDER
        rows.append(row)
    df = pd.DataFrame(rows)
    if "market_value" in df:
        df["weight_pct"] = df["market_value"] / df["market_value"].sum() * 100
    return df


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

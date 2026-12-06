"""Historical backtest of price-based signals on the stored daily prices.

How bias is controlled:
- No look-ahead: a signal uses data up to and including the signal day's close; entry is the
  NEXT trading day's open.
- Survivorship: every NSE symbol present in the stored files is tested, including ones that
  stopped trading later. If a stock stops trading before the planned exit, the last available
  close is used and the trade is marked "Exit data missing".
- Costs: a flat round-trip cost (default 0.4%: brokerage, taxes and slippage) is deducted.
- Liquidity is judged at the signal date (median turnover of the 20 days before).

Limits that cannot be engineered away: the stored history is short (see the summary), so 2, 3
and 5-year results do not exist; strategies that need financial statements are not tested,
because point-in-time fundamentals are not available; split adjustment is inferred.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from . import indices, patterns, prices, scan, technicals

ROOT = Path(__file__).resolve().parents[2]
BT_DIR = ROOT / "data" / "backtests"
HORIZONS = {"1M": 21, "3M": 63, "6M": 126, "1Y": 250}
COOLDOWN = 20
ROUND_TRIP_COST_PCT = 0.4
MIN_TURNOVER_CR = 1.0

STRATEGIES = {
    "BRK": "Breakout: 60-day closing high on 1.5x volume, above the 200-day average",
    "TRD": "Trend entry: close crosses above the 50-day average while it is above the 200-day average",
    "RB": "Rounding bottom: breakout confirmed on volume",
}


def signals(one: pd.DataFrame, with_patterns: bool = False) -> pd.DataFrame:
    """Signal flags per day for one adjusted instrument. Each flag uses only data up to that day."""
    c, v = one["close"], one["volume"]
    d50, d200 = technicals.sma(c, 50), technicals.sma(c, 200)
    prior_high = c.shift(1).rolling(60, min_periods=60).max()
    liquid = (one["turnover"].shift(1).rolling(20, min_periods=20).median() / 1e7) >= MIN_TURNOVER_CR
    out = pd.DataFrame(index=one.index)
    out["BRK"] = (c > prior_high) & (v >= 1.5 * technicals.sma(v, 20).shift(1)) & (c > d200) & liquid
    out["TRD"] = (c > d50) & (c.shift(1) <= d50.shift(1)) & (d50 > d200) & liquid
    out["RB"] = False
    if with_patterns:
        for i in range(220, len(one), 5):                     # checked weekly; uses rows up to i only
            if not liquid.iloc[i]:
                continue
            rb = patterns.rounding_bottom(one.iloc[: i + 1])
            if rb and rb["stage"] == "Breakout Confirmed" and rb["breakout_date"] >= one["date"].iloc[max(0, i - 4)]:
                out.iloc[i, out.columns.get_loc("RB")] = True
    return out.fillna(False)


def trades_for(one: pd.DataFrame, bench: pd.Series, symbol: str, with_patterns: bool = False,
               cost_pct: float = ROUND_TRIP_COST_PCT) -> list[dict]:
    one = one.sort_values("date").reset_index(drop=True)
    if len(one) < 222:
        return []
    sig = signals(one, with_patterns)
    dates, opens, closes = one["date"].tolist(), one["open"].to_numpy(), one["close"].to_numpy()
    suspect = np.flatnonzero(one["adj_suspect"].to_numpy()) if "adj_suspect" in one else np.array([], dtype=int)
    calendar = {d: n for n, d in enumerate(bench.index)}
    out = []
    for code in STRATEGIES:
        last = -COOLDOWN
        for i in np.flatnonzero(sig[code].to_numpy()):
            if i - last < COOLDOWN or i + 1 >= len(one):
                continue
            last = i
            entry_i, entry = i + 1, opens[i + 1]
            if not np.isfinite(entry) or entry <= 0:
                continue
            for label, days in HORIZONS.items():
                exit_i = entry_i + days
                if exit_i < len(one):
                    status = "Closed"
                elif dates[-1] < bench.index[-1] and calendar.get(dates[entry_i], len(calendar)) + days < len(calendar):
                    # The market traded through the planned exit date but this stock had stopped.
                    exit_i, status = len(one) - 1, "Exit data missing"
                else:
                    continue                                    # horizon not yet reached: not counted
                if ((suspect > i - 220) & (suspect <= exit_i)).any():
                    # An unexplained price jump inside the signal window or the holding period: the
                    # return would be an artefact of an unadjusted corporate action, so it is not counted.
                    out.append({"strategy_id": code, "symbol": symbol, "signal_date": dates[i], "horizon": label,
                                "status": "Excluded: suspected unadjusted corporate action"})
                    continue
                gross = (closes[exit_i] / entry - 1) * 100
                b0, b1 = bench.get(dates[entry_i]), bench.get(dates[exit_i])
                bench_ret = (b1 / b0 - 1) * 100 if b0 and b1 else np.nan
                path = closes[entry_i: exit_i + 1]
                out.append({"strategy_id": code, "strategy_name": STRATEGIES[code], "symbol": symbol,
                            "isin": one["isin"].iloc[i], "signal_date": dates[i], "entry_date": dates[entry_i],
                            "entry_price": entry, "exit_date": dates[exit_i], "exit_price": closes[exit_i],
                            "horizon": label, "holding_days": exit_i - entry_i, "gross_return_pct": gross,
                            "cost_pct": cost_pct, "net_return_pct": gross - cost_pct,
                            "benchmark_return_pct": bench_ret, "excess_return_pct": gross - cost_pct - bench_ret,
                            "max_drawdown_pct": (path.min() / entry - 1) * 100, "status": status})
    return out


def summarise(trades: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (code, horizon), g in trades.groupby(["strategy_id", "horizon"]):
        net = g["net_return_pct"]
        wins, losses = net[net > 0], net[net <= 0]
        rows.append({
            "strategy_id": code, "strategy_name": STRATEGIES[code], "horizon": horizon, "trades": len(g),
            "first_signal": g["signal_date"].min(), "last_signal": g["signal_date"].max(),
            "win_rate_pct": len(wins) / len(g) * 100, "avg_net_return_pct": net.mean(),
            "median_net_return_pct": net.median(), "avg_gain_pct": wins.mean() if len(wins) else np.nan,
            "avg_loss_pct": losses.mean() if len(losses) else np.nan,
            "gain_to_loss": abs(wins.mean() / losses.mean()) if len(wins) and len(losses) and losses.mean() != 0 else np.nan,
            "avg_benchmark_return_pct": g["benchmark_return_pct"].mean(),
            "avg_excess_return_pct": g["excess_return_pct"].mean(),
            "share_beating_benchmark_pct": (g["excess_return_pct"] > 0).mean() * 100,
            "avg_max_drawdown_pct": g["max_drawdown_pct"].mean(), "worst_trade_pct": net.min(),
            "exit_data_missing": int((g["status"] != "Closed").sum()),
        })
    if not rows:
        return pd.DataFrame()
    out = pd.DataFrame(rows)
    out["_h"] = out["horizon"].map({k: i for i, k in enumerate(HORIZONS)})
    return out.sort_values(["strategy_id", "_h"]).drop(columns="_h").reset_index(drop=True)


def run(with_patterns: bool = True, progress=None) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    allp = prices.load()
    nse = allp[(allp["exchange"] == "NSE") & allp["series"].isin(scan.NSE_MAIN_SERIES)
               & allp["isin"].str.match(r"^INE.{4}01")]
    nse = prices._one_row_per_day(nse, ["symbol", "date"])
    idx = indices.load()
    bench = idx[idx["index_name"] == "Nifty 50"].set_index("date")["close"].sort_index()
    out, groups = [], list(nse.groupby("symbol"))
    for n, (symbol, g) in enumerate(groups):
        if len(g) >= 222:
            out += trades_for(prices.adjust_for_corporate_actions(g), bench, symbol, with_patterns)
        if progress and n % 400 == 0:
            progress(n, len(groups))
    trades = pd.DataFrame(out)
    excluded = 0
    if len(trades):
        bad = trades["status"].str.startswith("Excluded")
        excluded, trades = int(bad.sum()), trades[~bad].reset_index(drop=True)
    dates = prices.available_dates()
    meta = {"history_from": dates[0], "history_to": dates[-1], "trading_days": len(dates),
            "symbols_tested": len(groups), "benchmark": "Nifty 50 (price index, no dividends)",
            "round_trip_cost_pct": ROUND_TRIP_COST_PCT, "trades_excluded_suspect_corporate_action": excluded,
            "benchmark_days_missing": int(len(dates) - len(bench))}
    return trades, summarise(trades) if len(trades) else pd.DataFrame(), meta


def save(trades: pd.DataFrame, summary: pd.DataFrame, meta: dict, base: Path = BT_DIR) -> None:
    import json
    base.mkdir(parents=True, exist_ok=True)
    trades.to_parquet(base / "trades.parquet", index=False, compression="zstd")
    summary.to_csv(base / "summary.csv", index=False)
    (base / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

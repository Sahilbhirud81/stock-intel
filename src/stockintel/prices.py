"""Daily price store: one Parquet file per trading day, never rewritten once saved."""
from __future__ import annotations

import datetime as dt
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from . import sources

ROOT = Path(__file__).resolve().parents[2]
PRICES_DIR = ROOT / "data" / "prices"
PRICE_FIELDS = ["open", "high", "low", "close", "prev_close"]


def path_for(d: dt.date, base: Path = PRICES_DIR) -> Path:
    return base / f"{d:%Y}" / f"{d:%Y-%m-%d}.parquet"


def update(days_back: int = 420, today: dt.date | None = None, pause: float = 0.4,
           progress=None, base: Path = PRICES_DIR) -> dict:
    """Download missing trading days. A day is saved only when both exchanges are available."""
    today = today or dt.date.today()
    summary = {"saved": [], "no_data": [], "errors": [], "already_present": 0}
    for offset in range(days_back, -1, -1):
        # Weekends are checked too: the exchanges hold special sessions (Budget day, Muhurat).
        d = today - dt.timedelta(days=offset)
        target = path_for(d, base)
        if target.exists():
            summary["already_present"] += 1
            continue
        try:
            nse, bse = sources.nse_bhavcopy(d), sources.bse_bhavcopy(d)
        except Exception as exc:  # network or format problem: report, do not save a partial day
            summary["errors"].append(f"{d}: {exc}")
            continue
        if nse is None and bse is None:
            summary["no_data"].append(str(d))
        elif nse is None or bse is None:
            summary["errors"].append(f"{d}: only one exchange file available; day not saved")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            pd.concat([nse, bse], ignore_index=True).to_parquet(target, index=False, compression="zstd")
            summary["saved"].append(str(d))
            if progress:
                progress(d, len(nse), len(bse))
        time.sleep(pause)
    return summary


def available_dates(base: Path = PRICES_DIR) -> list[str]:
    return sorted(p.stem for p in base.glob("*/*.parquet"))


def load(isins: list[str] | None = None, base: Path = PRICES_DIR,
         nse_symbols: list[str] | None = None) -> pd.DataFrame:
    """All stored prices, optionally limited to some ISINs (plus NSE rows for given symbols)."""
    pattern = (base / "*" / "*.parquet").as_posix()
    query = f"select * from read_parquet('{pattern}')"
    con = duckdb.connect()
    if isins is not None:
        con.register("wanted", pd.DataFrame({"isin": isins}))
        query += " where (isin in (select isin from wanted)"
        if nse_symbols:
            con.register("wanted_symbols", pd.DataFrame({"symbol": nse_symbols}))
            query += " or (exchange = 'NSE' and symbol in (select symbol from wanted_symbols))"
        query += ")"
    return con.execute(query + " order by isin, exchange, date").df()


def history_for(df: pd.DataFrame, isin: str, nse_symbol: str | None = None) -> pd.DataFrame:
    """One instrument's daily series from loaded prices.

    A face-value split gives a company a new ISIN, so an NSE-listed stock is followed by its
    NSE symbol to keep the history continuous; otherwise the ISIN is used (NSE first, then BSE).
    If the stock joined NSE recently, earlier days come from its BSE prices.
    """
    if isinstance(nse_symbol, str) and nse_symbol:
        nse = df[(df["exchange"] == "NSE") & (df["symbol"] == nse_symbol)]
        if len(nse):
            nse = _one_row_per_day(nse, ["date"])
            isins = set(nse["isin"]) | {isin}
            bse = df[(df["exchange"] == "BSE") & df["isin"].isin(isins) & (df["date"] < nse["date"].min())]
            bse = _one_row_per_day(bse, ["date"])
            return pd.concat([bse, nse]).sort_values("date").reset_index(drop=True)
    return primary_series(df[df["isin"] == isin])


def latest(base: Path = PRICES_DIR) -> pd.DataFrame:
    dates = available_dates(base)
    if not dates:
        return pd.DataFrame(columns=sources.PRICE_COLUMNS)
    d = dt.date.fromisoformat(dates[-1])
    return pd.read_parquet(path_for(d, base))


def primary_series(df: pd.DataFrame) -> pd.DataFrame:
    """One price series per ISIN: NSE where the stock trades there, otherwise BSE."""
    has_nse = df[df["exchange"] == "NSE"]["isin"].unique()
    keep = ((df["exchange"] == "NSE") & df["isin"].isin(has_nse)) | \
           ((df["exchange"] == "BSE") & ~df["isin"].isin(has_nse))
    out = _one_row_per_day(df[keep], ["isin", "date"])
    return out.sort_values(["isin", "date"]).reset_index(drop=True)


# Normal trading series first; block-deal and other special series only if nothing else exists.
SERIES_PRIORITY = {"EQ": 0, "BE": 1, "BZ": 2, "SM": 3, "ST": 4, "SZ": 5}


def _one_row_per_day(df: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    rank = df["series"].map(SERIES_PRIORITY).fillna(9)
    ordered = df.assign(_rank=rank).sort_values(["_rank", "volume"], ascending=[True, False])
    return ordered.drop_duplicates(keys, keep="first").drop(columns="_rank")


# Price ratios produced by common splits and bonus issues (new price / old price).
ACTION_RATIOS = [1 / 20, 1 / 10, 1 / 5, 1 / 4, 1 / 3, 2 / 5, 1 / 2, 3 / 5, 2 / 3, 3 / 4, 4 / 5, 5 / 6]


def detect_action_ratio(gap: float, isin_changed: bool) -> float | None:
    """Infer a split/bonus ratio from the overnight gap (open / previous close), or None.

    The exchange price files are unadjusted and carry no corporate-action flag, so this is
    an inference, not an official record:
    - ISIN changed (a face-value split does this) and the price opened at least 10% lower:
      nearest common ratio within 12%.
    - No ISIN change (a bonus issue): only gaps beyond -28%, which price bands rule out for
      ordinary trading, and only when within 8% of a common ratio of 2/3 or smaller.
    Small bonus issues (for example 1:4 or 1:10) are therefore NOT detected.
    """
    if gap is None or not np.isfinite(gap) or gap <= 0:
        return None
    if isin_changed and gap < 0.9:
        candidates, tolerance = ACTION_RATIOS, 0.12
    elif gap < 0.72:
        candidates, tolerance = [r for r in ACTION_RATIOS if r <= 2 / 3 + 1e-9], 0.08
    else:
        return None
    best = min(candidates, key=lambda r: abs(np.log(gap / r)))
    if abs(gap / best - 1) <= tolerance:
        return best
    if isin_changed and gap < 0.6:
        # A new ISIN together with a fall this large is a corporate action (for example a split and
        # a bonus on the same day), but the ratio is not a common one. The gap itself is used as an
        # approximate ratio: it is wrong by whatever the stock really moved overnight.
        return float(gap)
    return None


SUSPECT_GAP = (0.65, 1.5)    # an overnight move outside this range that was not adjusted is not believable


def adjust_for_corporate_actions(one: pd.DataFrame) -> pd.DataFrame:
    """Back-adjust one instrument's history for inferred splits and bonuses (see detect_action_ratio).

    Adds adj_event (True on an inferred ex-date), adj_ratio and adj_factor columns.
    """
    one = one.sort_values("date").reset_index(drop=True).copy()
    gap = one["open"] / one["prev_close"]
    if "isin" in one:
        isin_changed = (one["isin"] != one["isin"].shift(1)) & one["isin"].shift(1).notna()
    else:
        isin_changed = pd.Series(False, index=one.index)
    ratios = [detect_action_ratio(g, c) for g, c in zip(gap, isin_changed)]
    event = pd.Series([r is not None for r in ratios], index=one.index)
    step = pd.Series([r if r is not None else 1.0 for r in ratios], index=one.index)
    factor = step[::-1].cumprod()[::-1].shift(-1).fillna(1.0)   # applies to rows before each ex-date
    for col in ("open", "high", "low", "close"):
        one[col] = one[col] * factor
    one["prev_close"] = one["prev_close"] * factor * step        # the ex-date's previous close is pre-action
    one["volume"] = one["volume"] / factor
    one["adj_factor"] = factor
    one["adj_ratio"] = step.where(event)
    one["adj_event"] = event
    # Left unadjusted but too large to be ordinary trading: probably a bonus, demerger or capital
    # reduction the rules above cannot identify. Flagged so that callers can exclude the period.
    one["adj_suspect"] = ~event & ((gap < SUSPECT_GAP[0]) | (gap > SUSPECT_GAP[1])) & gap.notna()
    return one

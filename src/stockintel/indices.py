"""NSE index closes (one small Parquet per trading day) and industry classification."""
from __future__ import annotations

import datetime as dt
import io
import time
from pathlib import Path

import duckdb
import pandas as pd

from . import prices, sources

ROOT = Path(__file__).resolve().parents[2]
INDEX_DIR = ROOT / "data" / "indices"
INDUSTRY_FILE = ROOT / "data" / "universe" / "industry.csv"
INDEX_CLOSE = "https://nsearchives.nseindia.com/content/indices/ind_close_all_{d:%d%m%Y}.csv"
TOTAL_MARKET_LIST = "https://nsearchives.nseindia.com/content/indices/ind_niftytotalmarket_list.csv"
COLUMNS = ["date", "index_name", "open", "high", "low", "close", "pe", "pb", "div_yield"]


def parse_index_close(content: bytes) -> pd.DataFrame:
    raw = pd.read_csv(io.BytesIO(content), dtype=str)
    raw.columns = [c.strip() for c in raw.columns]
    num = lambda c: pd.to_numeric(raw[c], errors="coerce")   # "-" and blanks become missing
    out = pd.DataFrame({
        "date": pd.to_datetime(raw["Index Date"], format="%d-%m-%Y").dt.date.astype(str),
        "index_name": raw["Index Name"].str.strip(),
        "open": num("Open Index Value"), "high": num("High Index Value"), "low": num("Low Index Value"),
        "close": num("Closing Index Value"), "pe": num("P/E"), "pb": num("P/B"), "div_yield": num("Div Yield"),
    })
    return out[COLUMNS]


def path_for(d: dt.date, base: Path = INDEX_DIR) -> Path:
    return base / f"{d:%Y}" / f"{d:%Y-%m-%d}.parquet"


def update(pause: float = 0.3, base: Path = INDEX_DIR, dates: list[str] | None = None) -> dict:
    """Fetch index closes for every stored price day that has no index file yet."""
    summary = {"saved": 0, "already_present": 0, "no_data": [], "errors": []}
    for text in dates if dates is not None else prices.available_dates():
        d = dt.date.fromisoformat(text)
        target = path_for(d, base)
        if target.exists():
            summary["already_present"] += 1
            continue
        try:
            content = sources._get(INDEX_CLOSE.format(d=d))
            if content is None or not content.lstrip().startswith(b"Index Name"):
                summary["no_data"].append(text)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                parse_index_close(content).to_parquet(target, index=False, compression="zstd")
                summary["saved"] += 1
        except Exception as exc:
            summary["errors"].append(f"{text}: {exc}")
        time.sleep(pause)
    return summary


def load(base: Path = INDEX_DIR) -> pd.DataFrame:
    pattern = (base / "*" / "*.parquet").as_posix()
    return duckdb.connect().execute(
        f"select * from read_parquet('{pattern}') order by index_name, date").df()


def update_industry(path: Path = INDUSTRY_FILE) -> pd.DataFrame:
    """Industry of each Nifty Total Market constituent (about 750 companies), from NSE."""
    raw = pd.read_csv(io.BytesIO(sources._get(TOTAL_MARKET_LIST)), dtype=str)
    out = pd.DataFrame({"isin": raw["ISIN Code"].str.strip(), "nse_symbol": raw["Symbol"].str.strip(),
                        "company_name": raw["Company Name"].str.strip(), "industry": raw["Industry"].str.strip(),
                        "source": "NSE Nifty Total Market constituent list",
                        "last_verified": dt.date.today().isoformat()})
    path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(path, index=False)
    return out


def load_industry(path: Path = INDUSTRY_FILE) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str)

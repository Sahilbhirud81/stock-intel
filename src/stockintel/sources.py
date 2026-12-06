"""Downloads of public, official NSE and BSE files. No logins, no scraping of pages."""
from __future__ import annotations

import datetime as dt
import io
import zipfile

import pandas as pd
import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "Referer": "https://www.bseindia.com/"}
NSE_EQUITY_LIST = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
NSE_SME_LIST = "https://nsearchives.nseindia.com/emerge/corporates/content/SME_EQUITY_L.csv"
NSE_BHAV = "https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{d:%Y%m%d}_F_0000.csv.zip"
BSE_BHAV = "https://www.bseindia.com/download/BhavCopy/Equity/BhavCopy_BSE_CM_0_0_0_{d:%Y%m%d}_F_0000.CSV"

PRICE_COLUMNS = ["date", "exchange", "isin", "symbol", "code", "series", "name",
                 "open", "high", "low", "close", "prev_close", "volume", "turnover", "trades"]


def _get(url: str) -> bytes | None:
    """Return file bytes, or None when the file does not exist (holiday / not yet published)."""
    r = requests.get(url, headers=HEADERS, timeout=40)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.content


def _list(url: str) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(_get(url)), dtype=str, index_col=False)
    df.columns = [c.strip().upper().replace(" ", "_") for c in df.columns]
    df = df.loc[:, [c for c in df.columns if c and not c.startswith("UNNAMED")]]
    return df.apply(lambda s: s.str.strip())


def nse_equity_list() -> pd.DataFrame:
    return _list(NSE_EQUITY_LIST)


def nse_sme_list() -> pd.DataFrame:
    return _list(NSE_SME_LIST)


def normalise_bhavcopy(raw: pd.DataFrame, exchange: str) -> pd.DataFrame:
    """Map the exchanges' common UDiFF bhavcopy layout to our price columns (stocks only)."""
    raw = raw[raw["FinInstrmTp"].str.strip() == "STK"]
    text = lambda c: raw[c].astype(str).str.strip()
    num = lambda c: pd.to_numeric(raw[c], errors="coerce")
    out = pd.DataFrame({
        "date": pd.to_datetime(raw["TradDt"]).dt.date.astype(str),
        "exchange": exchange,
        "isin": text("ISIN"), "symbol": text("TckrSymb"), "code": text("FinInstrmId"),
        "series": text("SctySrs"), "name": text("FinInstrmNm"),
        "open": num("OpnPric"), "high": num("HghPric"), "low": num("LwPric"), "close": num("ClsPric"),
        "prev_close": num("PrvsClsgPric"), "volume": num("TtlTradgVol"),
        "turnover": num("TtlTrfVal"), "trades": num("TtlNbOfTxsExctd"),
    })
    return out[PRICE_COLUMNS].reset_index(drop=True)


def nse_bhavcopy(d: dt.date) -> pd.DataFrame | None:
    content = _get(NSE_BHAV.format(d=d))
    if content is None or not content.startswith(b"PK"):
        return None
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        raw = pd.read_csv(z.open(z.namelist()[0]), dtype=str)
    return normalise_bhavcopy(raw, "NSE")


def bse_bhavcopy(d: dt.date) -> pd.DataFrame | None:
    content = _get(BSE_BHAV.format(d=d))
    # On non-trading days BSE answers with a web page instead of "not found".
    if content is None or not content.lstrip().startswith(b"TradDt"):
        return None
    return normalise_bhavcopy(pd.read_csv(io.BytesIO(content), dtype=str), "BSE")

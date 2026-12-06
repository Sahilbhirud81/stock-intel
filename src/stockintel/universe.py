"""NSE/BSE security universe keyed by ISIN, and identity resolution for the holdings."""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
UNIVERSE_FILE = ROOT / "data" / "universe" / "universe.csv"
IDENTITY_FILE = ROOT / "data" / "portfolio" / "holdings_identity.csv"


def build(nse_eq: pd.DataFrame, nse_sme: pd.DataFrame, bse_bhav: pd.DataFrame,
          as_of: str | None = None) -> pd.DataFrame:
    """One row per ISIN. BSE membership comes from the BSE bhavcopy for the given day."""
    as_of = as_of or dt.date.today().isoformat()
    main = pd.DataFrame({"isin": nse_eq["ISIN_NUMBER"], "nse_symbol": nse_eq["SYMBOL"],
                         "nse_name": nse_eq["NAME_OF_COMPANY"], "nse_series": nse_eq["SERIES"],
                         "listing_date": nse_eq["DATE_OF_LISTING"], "nse_sme": False})
    sme = pd.DataFrame({"isin": nse_sme["ISIN_NUMBER"], "nse_symbol": nse_sme["SYMBOL"],
                        "nse_name": nse_sme["NAME_OF_COMPANY"], "nse_series": nse_sme["SERIES"],
                        "listing_date": nse_sme["DATE_OF_LISTING"], "nse_sme": True})
    nse = pd.concat([main, sme], ignore_index=True).drop_duplicates("isin", keep="first")
    bse = bse_bhav.rename(columns={"code": "bse_code", "symbol": "bse_symbol", "name": "bse_name",
                                   "series": "bse_group"})[["isin", "bse_code", "bse_symbol", "bse_name", "bse_group"]]
    bse = bse[bse["isin"].str.len() == 12].drop_duplicates("isin", keep="first")
    u = nse.merge(bse, on="isin", how="outer")
    on_nse, on_bse = u["nse_symbol"].notna(), u["bse_code"].notna()
    u["exchange"] = "BSE"
    u.loc[on_nse, "exchange"] = "NSE"
    u.loc[on_nse & on_bse, "exchange"] = "BOTH"
    u["company_name"] = u["nse_name"].fillna(u["bse_name"])
    u["sme_flag"] = u["nse_sme"].fillna(False).astype(bool) | u["bse_group"].isin(["M", "MT"])
    u["stock_id"] = u["isin"]
    u["security_master_source"] = "NSE equity lists; BSE bhavcopy"
    u["last_verified"] = as_of
    cols = ["stock_id", "isin", "company_name", "nse_symbol", "nse_series", "bse_code", "bse_symbol",
            "bse_group", "exchange", "sme_flag", "listing_date", "security_master_source", "last_verified"]
    return u[cols].sort_values("isin").reset_index(drop=True)


def save(u: pd.DataFrame, path: Path = UNIVERSE_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    u.to_csv(path, index=False)


def load(path: Path = UNIVERSE_FILE) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])


def resolve(symbols: list[str], u: pd.DataFrame) -> pd.DataFrame:
    """Match supplied symbols to the universe. Exact matches only; anything else is UNRESOLVED."""
    rows = []
    for s in symbols:
        hit, method = u[u["nse_symbol"] == s], "Exact NSE symbol"
        if hit.empty:
            hit, method = u[u["bse_symbol"] == s], "Exact BSE symbol"
        if len(hit) == 1:
            r = hit.iloc[0]
            rows.append({"supplied_symbol": s, "status": "RESOLVED", "method": method, "stock_id": r["stock_id"],
                         "isin": r["isin"], "company_name": r["company_name"], "nse_symbol": r["nse_symbol"],
                         "bse_code": r["bse_code"], "exchange": r["exchange"], "sme_flag": r["sme_flag"]})
        else:
            reason = "No exact symbol match" if hit.empty else f"{len(hit)} securities share this symbol"
            rows.append({"supplied_symbol": s, "status": "UNRESOLVED", "method": reason})
    return pd.DataFrame(rows)

"""Financial statements: import, storage, derived metrics, red flags and the fundamental score.

Source so far: the "Export to Excel" workbook that screener.in gives a logged-in user for one
company (sheet "Data Sheet", figures in Rs crore). The user downloads the files; this module
only reads them. Past periods are never overwritten: if a re-import carries a different figure
for a stored period, the stored figure stays and the difference is logged as a restatement.
"""
from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

import pandas as pd

from . import fincalc as fc

ROOT = Path(__file__).resolve().parents[2]
FUND_DIR = ROOT / "data" / "fundamentals"
INBOX = ROOT / "inbox" / "screener"
ANNUAL_FILE, QUARTERLY_FILE = FUND_DIR / "annual.csv", FUND_DIR / "quarterly.csv"
RESTATEMENTS_FILE = FUND_DIR / "restatements.csv"
SOURCE = "screener.in company export (user download)"

SECTIONS = {"PROFIT & LOSS": "pl", "QUARTERS": "q", "BALANCE SHEET": "bs", "CASH FLOW": "cf"}
LABELS = {
    "pl": {"sales": "revenue", "raw material cost": "raw_material", "change in inventory": "inventory_change",
           "power and fuel": "power_fuel", "other mfr. exp": "other_mfr", "employee cost": "employee_cost",
           "selling and admin": "selling_admin", "other expenses": "other_expenses", "other income": "other_income",
           "depreciation": "depreciation", "interest": "interest", "profit before tax": "pbt", "tax": "tax",
           "net profit": "net_profit", "dividend amount": "dividend"},
    "q": {"sales": "revenue", "expenses": "expenses", "other income": "other_income", "depreciation": "depreciation",
          "interest": "interest", "profit before tax": "pbt", "tax": "tax", "net profit": "net_profit",
          "operating profit": "operating_profit"},
    "bs": {"equity share capital": "share_capital", "reserves": "reserves", "borrowings": "total_debt",
           "other liabilities": "other_liabilities", "total": "total_assets", "net block": "net_block",
           "capital work in progress": "cwip", "investments": "investments", "other assets": "other_assets",
           "receivables": "receivables", "inventory": "inventory", "cash & bank": "cash",
           "no. of equity shares": "shares", "new bonus shares": "bonus_shares", "face value": "face_value"},
    "cf": {"cash from operating activity": "operating_cash_flow", "cash from investing activity": "investing_cash_flow",
           "cash from financing activity": "financing_cash_flow", "net cash flow": "net_cash_flow"},
}
EXPENSE_LINES = ["raw_material", "power_fuel", "other_mfr", "employee_cost", "selling_admin", "other_expenses"]


def _num(v):
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace(",", "").strip())
    except ValueError:
        return None


def _date(v):
    if isinstance(v, (dt.datetime, dt.date)):
        return (v.date() if isinstance(v, dt.datetime) else v).isoformat()
    try:
        return pd.to_datetime(str(v)).date().isoformat()
    except Exception:
        return None


def parse_screener(path: Path) -> dict:
    """Read one screener.in export. Returns {'company_name', 'annual': DataFrame, 'quarterly': DataFrame}."""
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    if "Data Sheet" not in wb.sheetnames:
        raise ValueError(f"{path.name}: no 'Data Sheet' sheet; not a screener.in export")
    rows = [list(r) for r in wb["Data Sheet"].iter_rows(values_only=True)]
    wb.close()
    company, section, dates, data, derived = None, None, {}, {}, {}
    for r in rows:
        label = str(r[0]).strip() if r and r[0] is not None else ""
        values = r[1:]
        key = label.rstrip(":").upper()
        if key == "COMPANY NAME":
            company = str(values[0]).strip() if values and values[0] else None
        elif key in SECTIONS:
            section = SECTIONS[key]
        elif key in ("PRICE", "DERIVED", "META"):
            section = key.lower()
        elif not label:
            continue
        elif label.lower() == "report date" and section in LABELS:
            dates[section] = [_date(v) for v in values]
        elif section in LABELS and label.lower() in LABELS[section]:
            field = LABELS[section][label.lower()]
            if section == "bs" and field == "total_assets" and "total_assets" in data.get("bs", {}):
                continue                                   # balance sheet has two equal "Total" rows
            data.setdefault(section, {})[field] = [_num(v) for v in values]
        elif section == "derived" and label.lower().startswith("adjusted equity shares"):
            derived["adj_shares_cr"] = [_num(v) for v in values]
    if "pl" not in data or "pl" not in dates:
        raise ValueError(f"{path.name}: profit and loss section not found")

    def table(section_keys: list[str]) -> pd.DataFrame:
        base = dates[section_keys[0]]
        out = pd.DataFrame({"period_end": base})
        for s in section_keys:
            index = {d: i for i, d in enumerate(dates.get(s, [])) if d}
            for field, vals in data.get(s, {}).items():
                out[field] = [vals[index[d]] if d in index and index[d] < len(vals) else None for d in base]
        return out[out["period_end"].notna()].reset_index(drop=True)

    annual = table(["pl", "bs", "cf"])
    if "adj_shares_cr" in derived:
        idx = {d: i for i, d in enumerate(dates.get("bs", dates["pl"])) if d}
        annual["adj_shares_cr"] = [derived["adj_shares_cr"][idx[d]] if d in idx and idx[d] < len(derived["adj_shares_cr"])
                                   else None for d in annual["period_end"]]
    annual = annual[annual["revenue"].notna() | annual["net_profit"].notna()].reset_index(drop=True)
    quarterly = table(["q"]) if "q" in data and "q" in dates else pd.DataFrame()
    if len(quarterly):
        quarterly = quarterly[quarterly["revenue"].notna()].reset_index(drop=True)
    return {"company_name": company, "annual": annual, "quarterly": quarterly}


# ---- derived statement lines ---------------------------------------------------

def derive_annual(a: pd.DataFrame, financial_company: bool = False) -> pd.DataFrame:
    a = a.sort_values("period_end").reset_index(drop=True).copy()
    for col in set(sum((list(v.values()) for v in LABELS.values()), [])) | {"adj_shares_cr"}:
        if col not in a:
            a[col] = None
    a = a.astype({c: "float64" for c in a.columns if c != "period_end"})
    expenses = a[EXPENSE_LINES].sum(axis=1, min_count=1)
    a["operating_profit"] = a["revenue"] + a["inventory_change"].fillna(0) - expenses
    a["ebitda"] = a["operating_profit"] + a["other_income"].fillna(0)
    a["ebit"] = a["pbt"] + a["interest"].fillna(0)
    a["total_equity"] = a["share_capital"] + a["reserves"]
    shares_cr = a["adj_shares_cr"].where(a["adj_shares_cr"] > 0, a["shares"] / 1e7)
    a["eps"] = (a["net_profit"] / shares_cr).where(shares_cr > 0)
    prev_eq, prev_debt = a["total_equity"].shift(1), a["total_debt"].shift(1)
    rows = a.to_dict("records")
    out = []
    for i, r in enumerate(rows):
        pe = prev_eq.iloc[i] if i else None
        pd_ = prev_debt.iloc[i] if i else None
        cap_now = r["total_equity"] + (r["total_debt"] or 0) if fc.ok(r["total_equity"]) else None
        cap_prev = pe + (pd_ if fc.ok(pd_) else 0) if fc.ok(pe) else None
        r["opm_pct"] = None if financial_company else fc.margin(r["operating_profit"], r["revenue"])
        r["ebitda_margin_pct"] = None if financial_company else fc.margin(r["ebitda"], r["revenue"])
        r["pat_margin_pct"] = fc.margin(r["net_profit"], r["revenue"])
        r["roe_pct"] = fc.roe(r["net_profit"], r["total_equity"], pe)
        r["roce_pct"] = None if financial_company else fc.roce(r["ebit"], cap_now, cap_prev)
        r["debt_to_equity"] = None if financial_company else (
            fc.ratio(r["total_debt"], r["total_equity"]) if fc.ok(r["total_debt"]) and r["total_debt"] > 0
            else 0.0 if fc.ok(r["total_equity"]) and r["total_equity"] > 0 and fc.ok(r["total_debt"]) else None)
        r["interest_coverage"] = None if financial_company else fc.ratio(r["ebit"], r["interest"])
        r["receivable_days"] = None if financial_company else (
            fc.ratio(r["receivables"], r["revenue"]) * 365 if fc.ratio(r["receivables"], r["revenue"]) is not None else None)
        r["inventory_days"] = None if financial_company else (
            fc.ratio(r["inventory"], r["revenue"]) * 365 if fc.ratio(r["inventory"], r["revenue"]) is not None else None)
        r["cfo_to_net_profit"] = fc.ratio(r["operating_cash_flow"], r["net_profit"])
        out.append(r)
    return pd.DataFrame(out)


def derive_quarterly(q: pd.DataFrame, shares_cr: float | None = None, financial_company: bool = False) -> pd.DataFrame:
    q = q.sort_values("period_end").reset_index(drop=True).copy()
    for col in LABELS["q"].values():
        if col not in q:
            q[col] = None
    q = q.astype({c: "float64" for c in q.columns if c != "period_end"})
    q["operating_profit"] = q["operating_profit"].where(q["operating_profit"].notna(), q["revenue"] - q["expenses"])
    q["ebitda"] = q["operating_profit"] + q["other_income"].fillna(0)
    q["eps"] = q["net_profit"] / shares_cr if shares_cr and shares_cr > 0 else None
    q["opm_pct"] = [None if financial_company else fc.margin(o, r) for o, r in zip(q["operating_profit"], q["revenue"])]
    for col, new in (("revenue", "revenue"), ("net_profit", "net_profit"), ("eps", "eps")):
        q[f"{new}_yoy_pct"] = [fc.growth(c, p) for c, p in zip(q[col], q[col].shift(4))]
        q[f"{new}_qoq_pct"] = [fc.growth(c, p) for c, p in zip(q[col], q[col].shift(1))]
    q["opm_change_qoq_pp"] = [fc.points_change(c, p) for c, p in zip(q["opm_pct"], pd.Series(q["opm_pct"]).shift(1))]
    q["opm_change_yoy_pp"] = [fc.points_change(c, p) for c, p in zip(q["opm_pct"], pd.Series(q["opm_pct"]).shift(4))]
    return q


# ---- storage (add-only) --------------------------------------------------------

def _store(new: pd.DataFrame, path: Path, stock_id: str, company: str) -> dict:
    """Add periods not yet stored. Stored periods are kept; differing figures are logged."""
    new = new.copy()
    new.insert(0, "stock_id", stock_id)
    new.insert(1, "company_name", company)
    new["source"], new["retrieved"] = SOURCE, dt.date.today().isoformat()
    old = pd.read_csv(path, dtype={"stock_id": str, "period_end": str}) if path.exists() else pd.DataFrame(columns=new.columns)
    mine = old[old["stock_id"] == stock_id].set_index("period_end")
    added, restated = [], []
    for _, row in new.iterrows():
        if row["period_end"] not in mine.index:
            added.append(row)
            continue
        for col in ("revenue", "net_profit", "operating_profit", "total_debt", "operating_cash_flow"):
            if col in row and col in mine.columns:
                a, b = mine.at[row["period_end"], col], row[col]
                if fc.ok(a) and fc.ok(b) and abs(float(a) - float(b)) > max(0.5, 0.005 * abs(float(a))):
                    restated.append({"stock_id": stock_id, "period_end": row["period_end"], "file": path.name,
                                     "field": col, "stored_value": a, "new_value": b,
                                     "seen_on": dt.date.today().isoformat()})
    if added:
        path.parent.mkdir(parents=True, exist_ok=True)
        pd.concat([old, pd.DataFrame(added)], ignore_index=True).sort_values(["stock_id", "period_end"]) \
            .to_csv(path, index=False)
    if restated:
        pd.DataFrame(restated).to_csv(RESTATEMENTS_FILE, mode="a", index=False, header=not RESTATEMENTS_FILE.exists())
    return {"added": len(added), "restated": len(restated)}


def _norm(name: str) -> str:
    name = re.sub(r"\b(limited|ltd|the|india|\(india\))\b", " ", str(name).lower())
    return re.sub(r"[^a-z0-9]", "", name)


def match_company(file_stem: str, company_name: str | None, universe: pd.DataFrame) -> pd.Series | None:
    """File name equal to the NSE symbol wins; otherwise a unique company-name match. Else None."""
    hit = universe[universe["nse_symbol"].astype(str).str.upper() == file_stem.strip().upper()]
    if len(hit) == 1:
        return hit.iloc[0]
    for candidate in (company_name, file_stem):
        if candidate:
            key = _norm(candidate)
            hit = universe[universe["company_name"].map(_norm) == key]
            if len(hit) == 1:
                return hit.iloc[0]
    return None


def import_inbox(universe: pd.DataFrame, inbox: Path = INBOX, annual_file: Path = ANNUAL_FILE,
                 quarterly_file: Path = QUARTERLY_FILE) -> list[dict]:
    results = []
    for f in sorted(inbox.glob("*.xlsx")):
        if f.name.startswith("~$"):
            continue
        try:
            parsed = parse_screener(f)
            who = match_company(f.stem, parsed["company_name"], universe)
            if who is None:
                results.append({"file": f.name, "status": "UNMATCHED",
                                "detail": f"Could not match '{parsed['company_name']}'. Rename the file to the NSE symbol."})
                continue
            a = _store(parsed["annual"], annual_file, who["stock_id"], who["company_name"])
            q = _store(parsed["quarterly"], quarterly_file, who["stock_id"], who["company_name"]) \
                if len(parsed["quarterly"]) else {"added": 0, "restated": 0}
            results.append({"file": f.name, "status": "IMPORTED", "stock_id": who["stock_id"],
                            "company": who["company_name"], "annual_added": a["added"], "quarterly_added": q["added"],
                            "restatements": a["restated"] + q["restated"]})
        except Exception as exc:
            results.append({"file": f.name, "status": "ERROR", "detail": str(exc)})
    return results


def load(annual_file: Path = ANNUAL_FILE, quarterly_file: Path = QUARTERLY_FILE) -> tuple[pd.DataFrame, pd.DataFrame]:
    kind = {"stock_id": str, "period_end": str}
    a = pd.read_csv(annual_file, dtype=kind) if annual_file.exists() else pd.DataFrame()
    q = pd.read_csv(quarterly_file, dtype=kind) if quarterly_file.exists() else pd.DataFrame()
    return a, q


# ---- metrics, red flags, score -------------------------------------------------

def _at(series: pd.Series, back: int):
    return series.iloc[-1 - back] if len(series) > back else None


def metrics(annual: pd.DataFrame, quarterly: pd.DataFrame, financial_company: bool = False) -> dict:
    """Latest growth and quality figures for one company from its raw stored statements."""
    a = derive_annual(annual, financial_company)
    last = a.iloc[-1]
    m = {"latest_fy": last["period_end"], "annual_years": len(a), "financial_company": financial_company,
         "revenue": last["revenue"], "net_profit": last["net_profit"], "eps": last["eps"],
         "opm_pct": last["opm_pct"], "roe_pct": last["roe_pct"], "roce_pct": last["roce_pct"],
         "debt_to_equity": last["debt_to_equity"], "interest_coverage": last["interest_coverage"],
         "total_debt": last["total_debt"], "cash": last["cash"], "operating_cash_flow": last["operating_cash_flow"]}
    for field, name in (("revenue", "revenue"), ("net_profit", "net_profit"), ("eps", "eps")):
        m[f"{name}_growth_pct"] = fc.growth(last[field], _at(a[field], 1))
        m[f"{name}_cagr_3y"] = fc.cagr(last[field], _at(a[field], 3), 3)
        m[f"{name}_cagr_5y"] = fc.cagr(last[field], _at(a[field], 5), 5)
    m["opm_change_yoy_pp"] = fc.points_change(last["opm_pct"], _at(a["opm_pct"], 1))
    m["roe_3y_avg"] = a["roe_pct"].tail(3).mean() if a["roe_pct"].tail(3).notna().all() else None
    m["roce_3y_avg"] = a["roce_pct"].tail(3).mean() if a["roce_pct"].tail(3).notna().all() else None
    t = a.tail(3)
    m["cfo_to_np_3y"] = fc.ratio(t["operating_cash_flow"].sum(), t["net_profit"].sum()) \
        if len(t) == 3 and t["operating_cash_flow"].notna().all() else None
    m["adj_shares_cr"] = last["adj_shares_cr"] if fc.ok(last["adj_shares_cr"]) else (
        last["shares"] / 1e7 if fc.ok(last["shares"]) else None)

    if quarterly is not None and len(quarterly):
        q = derive_quarterly(quarterly, m["adj_shares_cr"], financial_company)
        lq = q.iloc[-1]
        m.update({"latest_quarter": lq["period_end"], "quarters": len(q), "q_revenue": lq["revenue"],
                  "q_net_profit": lq["net_profit"], "q_eps": lq["eps"], "q_opm_pct": lq["opm_pct"],
                  "q_opm_prev_pct": _at(q["opm_pct"], 1), "q_opm_year_ago_pct": _at(q["opm_pct"], 4),
                  "q_opm_change_qoq_pp": lq["opm_change_qoq_pp"], "q_opm_change_yoy_pp": lq["opm_change_yoy_pp"],
                  "q_revenue_yoy_pct": lq["revenue_yoy_pct"], "q_revenue_qoq_pct": lq["revenue_qoq_pct"],
                  "q_net_profit_yoy_pct": lq["net_profit_yoy_pct"], "q_eps_yoy_pct": lq["eps_yoy_pct"]})
        rising = 0
        opm = [v for v in q["opm_pct"]]
        for i in range(len(opm) - 1, 0, -1):
            if fc.ok(opm[i]) and fc.ok(opm[i - 1]) and opm[i] > opm[i - 1]:
                rising += 1
            else:
                break
        m["consecutive_opm_rising_quarters"] = None if financial_company else rising
        if len(q) >= 4:
            ttm = q.tail(4)
            m["ttm_revenue"], m["ttm_net_profit"] = ttm["revenue"].sum(), ttm["net_profit"].sum()
            m["ttm_eps"] = ttm["eps"].sum() if ttm["eps"].notna().all() else None
        yoy = [v for v in q["net_profit_yoy_pct"].tail(2)]
        m["np_down_two_quarters"] = len(yoy) == 2 and all(fc.ok(v) and v < 0 for v in yoy)
    return m


def red_flags(annual: pd.DataFrame, financial_company: bool = False) -> list[str]:
    a = derive_annual(annual, financial_company)
    if len(a) < 2:
        return []
    flags, last, prev = [], a.iloc[-1], a.iloc[-2]
    np_g = fc.growth(last["net_profit"], prev["net_profit"])
    if fc.ok(np_g) and np_g > 0 and fc.ok(last["operating_cash_flow"]) and fc.ok(prev["operating_cash_flow"]) \
            and last["operating_cash_flow"] < prev["operating_cash_flow"] * 0.8:
        flags.append("Profit rose while operating cash flow fell more than 20%")
    cfo = a["operating_cash_flow"].tail(3)
    if cfo.notna().sum() >= 2 and (cfo < 0).sum() >= 2 and not financial_company:
        flags.append("Negative operating cash flow in 2 or more of the last 3 years")
    t = a.tail(3)
    r3 = fc.ratio(t["operating_cash_flow"].sum(), t["net_profit"].sum()) if t["operating_cash_flow"].notna().all() else None
    if fc.ok(r3) and r3 < 0.5 and not financial_company:
        flags.append("Operating cash flow under 50% of net profit over 3 years")
    if not financial_company:
        rev_g = fc.growth(last["revenue"], prev["revenue"])
        for field, label in (("receivables", "Receivables"), ("inventory", "Inventory")):
            g = fc.growth(last[field], prev[field])
            if fc.ok(g) and fc.ok(rev_g) and g > 25 and g > rev_g + 15:
                flags.append(f"{label} grew {g:.0f}% against revenue growth of {rev_g:.0f}%")
        debt_g = fc.growth(last["total_debt"], prev["total_debt"])
        if fc.ok(debt_g) and debt_g > 25 and fc.ok(last["debt_to_equity"]) and last["debt_to_equity"] > 1:
            flags.append(f"Debt up {debt_g:.0f}% with debt-to-equity above 1")
        if fc.ok(last["interest_coverage"]) and last["interest_coverage"] < 2:
            flags.append("Interest coverage below 2")
        opm = a["opm_pct"].tail(4).tolist()
        if len(opm) == 4 and all(fc.ok(v) for v in opm) and opm[3] < opm[2] < opm[1] < opm[0] \
                and opm[0] - opm[3] >= 2:
            flags.append(f"Operating margin fell 3 years in a row ({opm[0]:.1f}% to {opm[3]:.1f}%)")
    shares = a["adj_shares_cr"].tail(4).dropna().tolist()
    rises = sum(1 for i in range(1, len(shares)) if shares[i] > shares[i - 1] * 1.03)
    if rises >= 2:
        flags.append("Share count (bonus-adjusted) rose more than 3% in 2 or more of the last 3 years")
    if fc.ok(last["total_equity"]) and last["total_equity"] <= 0:
        flags.append("Negative shareholders' equity")
    return flags


GROWTH_STEPS = [(20, 10), (15, 8), (10, 6), (5, 3)]
PROFIT_STEPS = [(25, 10), (18, 8), (12, 6), (5, 3)]
RETURN_STEPS = [(25, 10), (20, 8), (15, 6), (10, 3)]


def score(m: dict, flags: list[str], technical_score=None, sector_score_45=None, price=None) -> dict:
    """The 100-point research score: ten parameters of 10 points each.

    A parameter with no data scores 0 and is listed in 'unavailable'. The score is a research
    ranking, not a probability of any outcome.
    """
    fin = m.get("financial_company")
    p, missing = {}, []
    p["revenue_growth"] = fc.ladder(m.get("revenue_cagr_3y"), GROWTH_STEPS)
    opm_pp = m.get("q_opm_change_yoy_pp") if fc.ok(m.get("q_opm_change_yoy_pp")) else m.get("opm_change_yoy_pp")
    p["opm_improvement"] = fc.ladder(opm_pp, [(3, 10), (1, 7), (0, 5), (-1, 2)])
    p["eps_growth"] = fc.ladder(m.get("eps_cagr_3y"), PROFIT_STEPS)
    p["net_profit_growth"] = fc.ladder(m.get("net_profit_cagr_3y"), PROFIT_STEPS)
    roe_s = fc.ladder(m.get("roe_pct"), RETURN_STEPS)
    p["roe_roce"] = roe_s if fin else (roe_s + fc.ladder(m.get("roce_pct"), RETURN_STEPS)) / 2
    p["order_book_visibility"] = 0.0
    missing.append("order_book_visibility")
    de, cf = m.get("debt_to_equity"), m.get("cfo_to_np_3y")
    debt_pts = 0.0 if not fc.ok(de) else 5 if de <= 0.3 else 4 if de <= 0.7 else 3 if de <= 1 else 1 if de <= 2 else 0
    p["debt_cash_flow"] = debt_pts + fc.ladder(cf, [(0.9, 5), (0.7, 4), (0.5, 2)])
    p["sector_growth"] = round(sector_score_45 / 45 * 10, 1) if fc.ok(sector_score_45) else 0.0
    p["technical_strength"] = round(technical_score / 10, 1) if fc.ok(technical_score) else 0.0
    pe = fc.ratio(price, m.get("ttm_eps")) if fc.ok(price) else None
    peg = fc.ratio(pe, m.get("eps_cagr_3y")) if fc.ok(pe) else None
    valuation = 0.0 if not fc.ok(peg) else 5 if peg <= 1 else 4 if peg <= 1.5 else 2 if peg <= 2 else 0
    p["valuation_governance"] = valuation          # governance half (5 points): no data source yet
    missing.append("governance (5 of 10 valuation and governance points)")
    for name, needs in (("revenue_growth", "revenue_cagr_3y"), ("eps_growth", "eps_cagr_3y"),
                        ("net_profit_growth", "net_profit_cagr_3y")):
        if not fc.ok(m.get(needs)):
            missing.append(name)
    if not fc.ok(opm_pp):
        missing.append("opm_improvement" + (" (not applicable to financial companies)" if fin else ""))
    if not fc.ok(sector_score_45):
        missing.append("sector_growth")
    if not fc.ok(technical_score):
        missing.append("technical_strength")
    if not fc.ok(peg):
        missing.append("valuation")
    fundamental = sum(p[k] for k in ("revenue_growth", "opm_improvement", "eps_growth", "net_profit_growth",
                                     "roe_roce", "debt_cash_flow"))
    return {"parts": p, "overall_score": round(sum(p.values()), 1),
            "fundamental_score": round(fundamental / 60 * 100, 1), "pe": pe, "peg": peg,
            "red_flag_count": len(flags), "unavailable": missing}

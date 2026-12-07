"""Indian_Stock_Market_Intelligence.xlsx: the 32-sheet workbook, regenerated from stored data.

The data files are the source of truth; the workbook is a view. Before each rebuild the previous
workbook is backed up and the user's own entries are read back: Configuration values, Watchlist
rows and notes, and the execution columns of Portfolio_Action_Log. Sheets with no data source yet
are created with their headers and left empty, never filled with invented values.
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import xlsxwriter

from . import config, fundamentals, indices, portfolio, review, scan, sectors, universe
from . import fincalc as fc

ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT / "output"
WORKBOOK = OUTPUT_DIR / "Indian_Stock_Market_Intelligence.xlsx"
WATCHLIST_FILE = ROOT / "data" / "watchlist.csv"
SNAPSHOT_FILE = portfolio.DATA_DIR / "daily_snapshots.csv"


def _c(text: str) -> list[str]:
    return [c.strip() for c in text.replace("\n", " ").split(",") if c.strip()]


SCHEMA = {
    "Sector_Analysis": _c("""Sector_ID, Sector_Name, Industry, Sector_Index, Current_Index_Value, 1W_Return_%, 1M_Return_%,
        3M_Return_%, 6M_Return_%, 1Y_Return_%, 50_DMA, 200_DMA, Relative_Strength_Nifty50, Relative_Strength_Nifty500,
        Market_Breadth_%, Advancing_Stocks, Declining_Stocks, New_52W_Highs, Earnings_Growth_%, Industry_Future_CAGR_%,
        Government_Capex_Support, Sector_Score, Sector_Rank, Sector_Classification, Last_Updated"""),
    "Sector_Stock_Ranking": _c("""Sector_ID, Sector_Name, Stock_ID, Company_Name, NSE_Symbol, BSE_Code, Market_Cap,
        Current_Price, Revenue_Growth_%, OPM_Growth_%, EPS_Growth_%, Net_Profit_Growth_%, Order_Book, ROE_%, ROCE_%,
        Debt_to_Equity, PE_Ratio, Fundamental_Score, Technical_Score, Sector_Score, Overall_Score, Sector_Rank, Risk_Rating"""),
    "NSE_BSE_Universe": _c("""Stock_ID, ISIN, Company_Name, NSE_Symbol, BSE_Code, Exchange, Sector_ID, Sector, Industry,
        Listing_Date, Market_Cap_Category, Listing_Status, SME_Flag, Liquidity_Status, Security_Master_Source, Last_Verified"""),
    "Master_Stock_List": _c("""Stock_ID, ISIN, Company_Name, NSE_Symbol, BSE_Code, Sector_ID, Sector_Name, Industry,
        Market_Cap, Market_Cap_Category, Current_Price, Previous_Close, Daily_Change_%, 52W_High, 52W_Low,
        Promoter_Holding_%, FII_Holding_%, DII_Holding_%, Promoter_Pledge_%, Fundamental_Score, Technical_Score,
        Overall_Score, Risk_Rating, Last_Updated, Data_Source"""),
    "Financial_Annual": _c("""Stock_ID, Company_Name, Financial_Year, Revenue, Operating_Profit, OPM_%, EBITDA,
        EBITDA_Margin_%, Depreciation, Interest_Expense, PBT, Net_Profit, EPS, Total_Assets, Total_Equity, Total_Debt,
        Cash, Operating_Cash_Flow, Investing_Cash_Flow, Financing_Cash_Flow, Free_Cash_Flow, ROE_%, ROCE_%,
        Debt_to_Equity, Interest_Coverage, Source, Reporting_Date"""),
    "Financial_Quarterly": _c("""Stock_ID, Company_Name, Financial_Year, Quarter, Revenue, Revenue_Previous_Quarter,
        Revenue_Previous_Year, Revenue_Growth_QoQ_%, Revenue_Growth_YoY_%, Operating_Profit, OPM_%,
        Previous_Quarter_OPM_%, Previous_Year_OPM_%, OPM_Change_QoQ, OPM_Change_YoY, EBITDA, Net_Profit,
        Previous_Year_Net_Profit, Net_Profit_Growth_YoY_%, EPS, Previous_Year_EPS, EPS_Growth_YoY_%,
        Operating_Cash_Flow, Exceptional_Income, Result_Date, Source"""),
    "OPM_EPS_Profit_Growth": _c("""Stock_ID, Company_Name, Sector, Latest_OPM, Previous_Quarter_OPM, Previous_Year_OPM,
        OPM_Improvement_QoQ, OPM_Improvement_YoY, Consecutive_OPM_Rising_Quarters, Latest_EPS, Previous_Year_EPS,
        EPS_Growth_%, EPS_CAGR_3Y, EPS_CAGR_5Y, Latest_Net_Profit, Previous_Year_Net_Profit, Net_Profit_Growth_%,
        Net_Profit_CAGR_3Y, Net_Profit_CAGR_5Y, Revenue_Growth_%, Operating_Cash_Flow, OPM_Trend, EPS_Trend,
        Net_Profit_Trend, Growth_Classification, Growth_Score"""),
    "Order_Book_Analysis": _c("""Stock_ID, Company_Name, Sector, Previous_Order_Book, Current_Order_Book,
        Order_Book_Growth_%, New_Orders_Received, Cancelled_Orders, Executed_Orders, Annual_Revenue,
        Order_Book_to_Revenue, Book_to_Bill, Order_Book_As_Of, Order_Award_Status, Customer_Concentration,
        Government_Orders_%, Private_Orders_%, Export_Orders_%, Expected_Execution_Period, Management_Guidance,
        Execution_Risk, Order_Book_Score, Source"""),
    "Fundamental_Analysis": _c("""Stock_ID, Company_Name, Sector, Revenue_Growth_Score, OPM_Score, EPS_Score,
        Net_Profit_Score, ROE_Score, ROCE_Score, Debt_Score, Cash_Flow_Score, Order_Book_Score, Valuation_Score,
        Promoter_Score, Governance_Score, Fundamental_Score, Financial_Quality, Valuation_Status, Red_Flag_Count,
        Research_Conclusion"""),
    "Technical_Analysis": _c("""Stock_ID, Company_Name, Sector, Current_Price, 20_DMA, 50_DMA, 100_DMA, 200_DMA, RSI_14,
        MACD, ADX, ATR, Average_Volume_20D, Current_Volume, Volume_Ratio, Relative_Strength, Support_Level,
        Resistance_Level, Pattern_Detected, Breakout_Status, Technical_Score, Last_Updated"""),
    "Rounding_Bottom_Stocks": _c("""Stock_ID, Company_Name, Sector, Current_Price, Pattern_Formation_Date,
        Pattern_Duration, Pattern_Stage, Previous_Resistance, Base_Low, Neckline, Breakout_Price, Volume_Confirmation,
        Retest_Status, Pattern_Confidence, Potential_Measured_Target, Support_Level, Invalidation_Level,
        Risk_Reward_Ratio, Fundamental_Score, Technical_Score, Pattern_Status"""),
    "Multibagger_Candidates": _c("""Stock_ID, Company_Name, Sector, Market_Cap, Current_Price, Revenue_CAGR_3Y,
        Revenue_CAGR_5Y, OPM_Growth, EPS_CAGR_3Y, EPS_CAGR_5Y, Net_Profit_CAGR_3Y, Net_Profit_CAGR_5Y, ROE, ROCE,
        Debt_to_Equity, Operating_Cash_Flow, Order_Book, Order_Book_to_Revenue, Sector_Score, Fundamental_Score,
        Technical_Score, Valuation_Score, Governance_Score, Overall_Score, Risk_Rating, Investment_Thesis,
        Major_Risks, Research_Status"""),
    "Stock_Comparison": _c("""Stock_ID, Company_Name, Sector, Market_Cap, Revenue_Growth, OPM, OPM_Growth, EPS,
        EPS_Growth, Net_Profit, Net_Profit_Growth, ROE, ROCE, Debt_to_Equity, Order_Book, Order_Book_to_Revenue, PE,
        Fundamental_Score, Technical_Score, Overall_Score, Risk_Rating"""),
    "Watchlist": _c("""Watchlist_ID, Stock_ID, Company_Name, Sector, Date_Added, Reference_Price, Latest_Price,
        Price_Change_%, Fundamental_Score, Previous_Score, Score_Change, Technical_Status, OPM_Trend, EPS_Trend,
        Net_Profit_Trend, Order_Book_Trend, Investment_Thesis, Target_Review_Date, Personal_Notes, Watchlist_Status"""),
    "Stock_Alerts": _c("""Alert_ID, Stock_ID, Company_Name, Alert_Date, Alert_Type, Previous_Value, Current_Value,
        Change_%, Alert_Description, Severity, Source, Alert_Status"""),
    "Risk_Analysis": _c("""Stock_ID, Company_Name, Sector, Financial_Risk, Debt_Risk, Valuation_Risk, Liquidity_Risk,
        Governance_Risk, Promoter_Pledge_Risk, Cash_Flow_Risk, Order_Execution_Risk, Technical_Risk,
        Overall_Risk_Score, Risk_Classification, Major_Red_Flags, Analyst_Comments, Last_Updated"""),
    "Historical_Backtesting": _c("""Strategy_ID, Strategy_Name, Stock_ID, Company_Name, Signal_Date, Entry_Price,
        Exit_Date, Exit_Price, Holding_Period_Days, Gross_Return_%, Transaction_Cost, Net_Return_%,
        Benchmark_Return_%, Excess_Return_%, Maximum_Drawdown, Signal_Status, Data_Quality, Backtest_Notes"""),
    "News_Announcements": _c("""News_ID, Stock_ID, Company_Name, Sector, Publication_Date, Event_Date,
        Announcement_Type, Headline, News_Summary, Business_Impact, Risk_or_Opportunity, Source_Name, Source_URL,
        Verification_Status"""),
    "Scan_History": _c("""Scan_ID, Scan_Date, Scan_Time, Scanner_Name, Exchange, Total_Stocks_Scanned, Stocks_Selected,
        Stocks_Rejected, Scan_Status, Errors, Duration, Data_Freshness, Report_File"""),
    "Data_Source_Log": _c("""Record_ID, Stock_ID, Metric_Name, Metric_Value, Reporting_Period, Source_Name, Source_URL,
        Retrieval_Timestamp, Last_Verified, Data_Frequency, Data_Status, Data_Quality, Remarks"""),
    "Configuration": _c("Parameter, Value, Notes"),
    "Data_Dictionary": _c("""Sheet_Name, Table_Name, Column_Name, Description, Data_Type, Unit, Calculation_Method,
        Data_Source, Refresh_Frequency, Mandatory_or_Optional"""),
    "Portfolio_Holdings": _c("""Stock_ID, Company_Name, NSE_Symbol, BSE_Code, ISIN, Sector, Quantity, Average_Cost,
        Initial_Invested_Value, Latest_Price, Current_Market_Value, Unrealized_PL, Unrealized_Return_%,
        Portfolio_Weight_%, Fundamental_Score, Technical_Score, Recommended_Action, Investment_Thesis, Last_Reviewed"""),
    "Portfolio_Daily_Snapshot": _c("""Snapshot_Date, Stock_ID, Quantity, Closing_Price, Market_Value, Daily_Change_%,
        Unrealized_PL, Fundamental_Score, Technical_Score, Sector_Score, Action, Data_Source"""),
    "Portfolio_Action_Log": _c("""Action_ID, Date, Stock_ID, Company_Name, Action_Type, Existing_Quantity,
        Suggested_Quantity, Entry_Zone, Exit_Zone, Invalidation_Level, Target_1, Target_2, Reason, Evidence_Source,
        Risk_Level, Valid_Until, Review_Status, User_Executed, Actual_Execution_Price, Outcome"""),
    "Quarterly_Results_Review": _c("""Stock_ID, Company_Name, Quarter, Result_Date, Revenue, Revenue_Growth,
        Operating_Profit, OPM, OPM_Change, EBITDA, Net_Profit, Net_Profit_Growth, EPS, EPS_Growth,
        Operating_Cash_Flow, Exceptional_Items, Guidance_Change, Result_Classification, Investment_Thesis_Impact,
        Source_URL"""),
    "Concall_Analysis": _c("""Stock_ID, Company_Name, Concall_Quarter, Call_Date, Speaker, Discussion_Topic,
        Management_Statement, Guidance, Order_Book_Update, Revenue_Outlook, Margin_Outlook, Capex_Outlook,
        Risk_Identified, Previous_Guidance, Actual_Performance, Management_Credibility, Investment_Impact,
        Recording_URL, Transcript_URL"""),
    "Market_Wide_Scan": _c("""Scan_Date, Stock_ID, Company_Name, NSE_Symbol, BSE_Code, Sector, Current_Price,
        Revenue_Growth, OPM_Growth, EPS_Growth, Net_Profit_Growth, ROCE, Debt_to_Equity, Fundamental_Score,
        Technical_Score, Sector_Score, Overall_Score, Pattern, Liquidity_Status, Risk_Rating, Screening_Status"""),
    "Market_Top_Rankings": _c("""Ranking_Date, Strategy_Name, Rank, Stock_ID, Company_Name, Sector, Current_Price,
        Research_Score, Main_Reason, Key_Risk, Data_Quality, Source"""),
    "Portfolio_Peer_Comparison": _c("""Stock_ID, Portfolio_Company, Sector, Peer_Stock_ID, Peer_Company, Market_Cap,
        Revenue_Growth, OPM, OPM_Growth, EPS_Growth, Net_Profit_Growth, ROCE, Debt_to_Equity, Order_Book, PE,
        Fundamental_Score, Technical_Score, Relative_Valuation, Comparison_Conclusion"""),
    "Market_Coverage_Log": _c("""Scan_ID, Date, Total_NSE_Eligible, Total_BSE_Eligible, Unique_Companies,
        Successfully_Scanned, Missing_Financial_Data, Stale_Price_Data, Excluded_Securities, Shortlisted_Stocks,
        Deep_Research_Stocks, Provider_Failures, Coverage_%, Scan_Status, Last_Updated"""),
}
ORDER = ["Dashboard", "Sector_Analysis", "Sector_Stock_Ranking", "NSE_BSE_Universe", "Master_Stock_List",
         "Financial_Annual", "Financial_Quarterly", "OPM_EPS_Profit_Growth", "Order_Book_Analysis",
         "Fundamental_Analysis", "Technical_Analysis", "Rounding_Bottom_Stocks", "Multibagger_Candidates",
         "Stock_Comparison", "Watchlist", "Stock_Alerts", "Risk_Analysis", "Historical_Backtesting",
         "News_Announcements", "Scan_History", "Data_Source_Log", "Configuration", "Data_Dictionary",
         "Portfolio_Holdings", "Portfolio_Daily_Snapshot", "Portfolio_Action_Log", "Quarterly_Results_Review",
         "Concall_Analysis", "Market_Wide_Scan", "Market_Top_Rankings", "Portfolio_Peer_Comparison",
         "Market_Coverage_Log"]
NOT_BUILT: dict = {}            # sheets with no data source at all (none at present)
SHEET_NOTES: dict = {}          # one-line note shown above a table; filled by build_frames
BACKTEST_SHEET_ROWS = 5000


def _document_frames(u: pd.DataFrame, industry_of: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Order-book and concall rows extracted from documents the user supplied."""
    from . import research
    by_symbol = u.dropna(subset=["nse_symbol"]).drop_duplicates("nse_symbol").set_index("nse_symbol")

    def identify(t: pd.DataFrame) -> pd.DataFrame:
        t = t.copy()
        t["stock_id"] = t["symbol"].map(by_symbol["stock_id"])
        t["company_name"] = t["symbol"].map(by_symbol["company_name"]).fillna(t["symbol"])
        t["sector"] = t["symbol"].map(by_symbol["isin"]).map(industry_of)
        t["source"] = t["source_document"].astype(str) + " (" + t["extraction"].astype(str) + ")"
        return t

    ob = research.load_table("orderbook")
    if len(ob):
        ob = identify(ob)
        num = lambda c: pd.to_numeric(ob.get(c), errors="coerce")
        prev, cur, rev = num("previous_order_book"), num("current_order_book"), num("annual_revenue")
        ob["growth"] = ((cur / prev - 1) * 100).where((prev > 0) & cur.notna())
        ob["to_revenue"] = (cur / rev).where((rev > 0) & cur.notna())
        ob["guidance_note"] = ob["management_guidance"].fillna("").astype(str) + \
            ob["unit"].map(lambda v: f" [amounts in {v}]" if isinstance(v, str) else " [unit not stated]")
    cc = research.load_table("concall")
    if len(cc):
        cc = identify(cc)
    SHEET_NOTES["Order_Book_Analysis"] = (
        "Extracted by AI from documents you supplied (orderbook-review). Confirmed orders only. Verify every figure "
        "against the original. Order_Book_Score is not calculated." if len(ob) else
        "Empty: no order-book document has been reviewed yet. Run: orderbook-review SYMBOL file.pdf")
    SHEET_NOTES["Concall_Analysis"] = (
        "Extracted by AI from transcripts you supplied (concall-review). No recording was listened to. Verify "
        "against the transcript." if len(cc) else
        "Empty: no concall transcript has been reviewed yet. Run: concall-review SYMBOL transcript.pdf")
    return (fit(ob, "Order_Book_Analysis", {
        "Stock_ID": "stock_id", "Company_Name": "company_name", "Sector": "sector",
        "Previous_Order_Book": "previous_order_book", "Current_Order_Book": "current_order_book",
        "Order_Book_Growth_%": "growth", "New_Orders_Received": "new_orders_received",
        "Cancelled_Orders": "cancelled_orders", "Executed_Orders": "executed_orders", "Annual_Revenue": "annual_revenue",
        "Order_Book_to_Revenue": "to_revenue", "Order_Book_As_Of": "order_book_as_of",
        "Order_Award_Status": "order_award_status", "Customer_Concentration": "customer_concentration",
        "Government_Orders_%": "government_orders_pct", "Private_Orders_%": "private_orders_pct",
        "Export_Orders_%": "export_orders_pct", "Expected_Execution_Period": "expected_execution_period",
        "Management_Guidance": "guidance_note", "Execution_Risk": "execution_risk", "Source": "source"}),
        fit(cc, "Concall_Analysis", {
            "Stock_ID": "stock_id", "Company_Name": "company_name", "Concall_Quarter": "concall_quarter",
            "Call_Date": "call_date", "Speaker": "speaker", "Discussion_Topic": "discussion_topic",
            "Management_Statement": "management_statement", "Guidance": "guidance",
            "Order_Book_Update": "order_book_update", "Revenue_Outlook": "revenue_outlook",
            "Margin_Outlook": "margin_outlook", "Capex_Outlook": "capex_outlook", "Risk_Identified": "risk_identified",
            "Transcript_URL": "source"}))


def _backtest_frame(u: pd.DataFrame) -> pd.DataFrame:
    from . import backtest
    path = backtest.BT_DIR / "trades.parquet"
    if not path.exists():
        SHEET_NOTES["Historical_Backtesting"] = "Empty: no backtest has been run yet. Run: python -m stockintel backtest"
        return fit(None, "Historical_Backtesting", {})
    t = pd.read_parquet(path)
    meta = json.loads((backtest.BT_DIR / "meta.json").read_text(encoding="utf-8"))
    total = len(t)
    t = t.sort_values(["signal_date", "symbol", "horizon"], ascending=[False, True, True]).head(BACKTEST_SHEET_ROWS).copy()
    ids = u.drop_duplicates("isin").set_index("isin")
    t["stock_id"] = t["isin"].map(ids["stock_id"])
    t["company_name"] = t["isin"].map(ids["company_name"]).fillna(t["symbol"])
    t["quality"] = "Official exchange prices; split adjustment inferred"
    t["notes"] = "Horizon " + t["horizon"] + "; entry at next day's open on " + t["entry_date"].astype(str)
    SHEET_NOTES["Historical_Backtesting"] = (
        f"Past signals only, not a forecast. History {meta['history_from']} to {meta['history_to']} "
        f"({meta['trading_days']} trading days), so results over 2, 3 and 5 years do not exist. Benchmark: "
        f"{meta['benchmark']}. Costs {meta['round_trip_cost_pct']}% per round trip. Showing the latest {len(t):,} of "
        f"{total:,} trades; all are in data/backtests/trades.parquet, summary in data/backtests/summary.csv.")
    return fit(t, "Historical_Backtesting", {
        "Strategy_ID": "strategy_id", "Strategy_Name": "strategy_name", "Stock_ID": "stock_id",
        "Company_Name": "company_name", "Signal_Date": "signal_date", "Entry_Price": "entry_price",
        "Exit_Date": "exit_date", "Exit_Price": "exit_price", "Holding_Period_Days": "holding_days",
        "Gross_Return_%": "gross_return_pct", "Transaction_Cost": "cost_pct", "Net_Return_%": "net_return_pct",
        "Benchmark_Return_%": "benchmark_return_pct", "Excess_Return_%": "excess_return_pct",
        "Maximum_Drawdown": "max_drawdown_pct", "Signal_Status": "status", "Data_Quality": "quality",
        "Backtest_Notes": "notes"})
SOURCES = {
    "prices": ("NSE and BSE daily bhavcopy", "https://www.nseindia.com/all-reports", "Daily"),
    "universe": ("NSE equity lists; BSE daily bhavcopy", "https://www.nseindia.com/market-data/securities-available-for-trading", "Daily"),
    "indices": ("NSE index close file", "https://www.nseindia.com/all-reports", "Daily"),
    "industry": ("NSE Nifty Total Market constituent list", "https://www.niftyindices.com", "On update"),
    "fundamentals": (fundamentals.SOURCE, "https://www.screener.in", "When the user imports files"),
    "portfolio": ("User-supplied broker snapshot", "", "On user update"),
}


def fit(df: pd.DataFrame | None, sheet: str, mapping: dict, constants: dict | None = None) -> pd.DataFrame:
    """Shape a frame to the sheet's exact columns. Columns without a source stay empty."""
    cols = SCHEMA[sheet]
    if df is None or len(df) == 0:
        return pd.DataFrame(columns=cols)
    out = pd.DataFrame(index=df.index)
    for c in cols:
        src = mapping.get(c)
        out[c] = df[src] if isinstance(src, str) and src in df.columns else None
    for c, v in (constants or {}).items():
        out[c] = v
    return out.reset_index(drop=True)


# ---- user entries read back from the previous workbook --------------------------

def read_back(path: Path = WORKBOOK) -> dict:
    """Configuration values, Watchlist rows and action-log execution columns typed in by the user."""
    found = {"config": None, "watchlist": None, "executions": None}
    if not path.exists():
        return found
    try:
        sheets = pd.read_excel(path, sheet_name=["Configuration", "Watchlist", "Portfolio_Action_Log"], dtype=object)
    except Exception:
        return found
    cfg = sheets["Configuration"].dropna(subset=["Parameter"])
    values = {}
    for name, value in zip(cfg["Parameter"], cfg["Value"]):
        if name in config.DEFAULTS:
            default = config.DEFAULTS[name]
            if isinstance(default, list):
                values[name] = [s.strip() for s in str(value).split(",") if s.strip()] if pd.notna(value) else []
            else:
                values[name] = None if pd.isna(value) else value
    found["config"] = values
    # A sheet whose header row is not where it is expected is left alone rather than guessed at.
    wl = sheets["Watchlist"].dropna(subset=["Stock_ID"]) if "Stock_ID" in sheets["Watchlist"].columns else []
    found["watchlist"] = wl if len(wl) else None
    al = sheets["Portfolio_Action_Log"].dropna(subset=["Action_ID"]) \
        if "Action_ID" in sheets["Portfolio_Action_Log"].columns else []
    found["executions"] = al[["Action_ID", "Review_Status", "User_Executed", "Actual_Execution_Price", "Outcome"]] if len(al) else None
    return found


def apply_read_back(found: dict) -> None:
    if found["config"]:
        config.save({**config.load(), **found["config"]})
    if found["watchlist"] is not None:
        WATCHLIST_FILE.parent.mkdir(parents=True, exist_ok=True)
        found["watchlist"].to_csv(WATCHLIST_FILE, index=False)
    if found["executions"] is not None and review.ACTION_LOG.exists():
        log = pd.read_csv(review.ACTION_LOG, dtype=str).set_index("action_id")
        for r in found["executions"].to_dict("records"):
            if r["Action_ID"] in log.index:
                for col, src in (("review_status", "Review_Status"), ("user_executed", "User_Executed"),
                                 ("actual_execution_price", "Actual_Execution_Price"), ("outcome", "Outcome")):
                    if pd.notna(r[src]):
                        log.at[r["Action_ID"], col] = str(r[src])
        log.reset_index().to_csv(review.ACTION_LOG, index=False)


def append_snapshot(holdings: pd.DataFrame, path: Path = SNAPSHOT_FILE) -> int:
    """Add today's portfolio snapshot. Existing dates are never rewritten."""
    old = pd.read_csv(path, dtype={"snapshot_date": str, "stock_id": str}) if path.exists() else pd.DataFrame()
    have = set(zip(old["snapshot_date"], old["stock_id"])) if len(old) else set()
    rows = [{"snapshot_date": r["price_date"], "stock_id": r["stock_id"], "quantity": r["quantity"],
             "closing_price": r["close"], "market_value": r["market_value"], "daily_change_pct": r["chg_1d_pct"],
             "unrealized_pl": r["unrealized_pl"], "fundamental_score": r["fundamental_score"],
             "technical_score": r["technical_score"], "action": r["recommended_action"],
             "data_source": f"{r['price_exchange']} bhavcopy"}
            for r in holdings.to_dict("records")
            if pd.notna(r.get("price_date")) and (r["price_date"], r["stock_id"]) not in have]
    if rows:
        pd.concat([old, pd.DataFrame(rows)], ignore_index=True).to_csv(path, index=False)
    return len(rows)


# ---- building the sheet data ----------------------------------------------------

def _trend(values) -> str:
    v = [x for x in values if fc.ok(x)]
    if len(v) < 3:
        return "N/A"
    return "Rising" if v[-1] > v[-2] > v[-3] else "Falling" if v[-1] < v[-2] < v[-3] else "Mixed"


def _financial_frames(annual, quarterly, names, fin_ids):
    fa, fq, growth, qrr = [], [], [], []
    for sid, a in (annual.groupby("stock_id") if len(annual) else []):
        fin = sid in fin_ids
        d = fundamentals.derive_annual(a, fin)
        d["stock_id"], d["company_name"] = sid, names.get(sid, a["company_name"].iloc[0])
        d["source"] = fundamentals.SOURCE
        fa.append(d)
        q = quarterly[quarterly["stock_id"] == sid] if len(quarterly) else quarterly
        m = fundamentals.metrics(a, q, fin)
        row = {"stock_id": sid, "company_name": d["company_name"].iloc[0], **m,
               "eps_prev": d["eps"].iloc[-2] if len(d) > 1 else None,
               "np_prev": d["net_profit"].iloc[-2] if len(d) > 1 else None,
               "opm_trend": _trend(d["opm_pct"].tail(3)), "eps_trend": _trend(d["eps"].tail(3)),
               "np_trend": _trend(d["net_profit"].tail(3))}
        good = sum(1 for k in ("revenue_growth_pct", "eps_growth_pct", "net_profit_growth_pct") if fc.ok(m.get(k)) and m[k] >= 15)
        row["growth_class"] = ["Weak", "Moderate", "Good", "Strong"][good]
        row["growth_score"] = round((fc.ladder(m.get("revenue_cagr_3y"), fundamentals.GROWTH_STEPS)
                                     + fc.ladder(m.get("eps_cagr_3y"), fundamentals.PROFIT_STEPS)
                                     + fc.ladder(m.get("net_profit_cagr_3y"), fundamentals.PROFIT_STEPS)) / 30 * 100, 1)
        growth.append(row)
        if len(q):
            dq = fundamentals.derive_quarterly(q, m.get("adj_shares_cr"), fin)
            dq["stock_id"], dq["company_name"], dq["source"] = sid, row["company_name"], fundamentals.SOURCE
            for col in ("revenue", "opm_pct", "net_profit", "eps"):
                dq[f"{col}_prev_q"], dq[f"{col}_prev_y"] = dq[col].shift(1), dq[col].shift(4)
            end = pd.to_datetime(dq["period_end"])
            dq["quarter"] = "Q" + (((end.dt.month - 4) % 12) // 3 + 1).astype(str)
            dq["financial_year"] = "FY" + (end.dt.year + (end.dt.month > 3)).astype(str)
            dq["classification"] = [classify_result(r) for r in dq.to_dict("records")]
            fq.append(dq)
    cat = lambda frames: pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    return cat(fa), cat(fq), pd.DataFrame(growth)


def classify_result(r: dict) -> str:
    """Quarter classification from year-on-year revenue, net profit and margin change."""
    rev, np_, pp = r.get("revenue_yoy_pct"), r.get("net_profit_yoy_pct"), r.get("opm_change_yoy_pp")
    if not fc.ok(rev) or not fc.ok(np_):
        return "N/A"
    margin_ok = (not fc.ok(pp)) or pp >= 0
    if rev >= 25 and np_ >= 40 and margin_ok:
        return "Exceptional"
    if rev >= 12 and np_ >= 15 and margin_ok:
        return "Strong"
    if rev < 0 and np_ < -15:
        return "Deteriorating"
    if rev < 3 and np_ < 0:
        return "Weak"
    if (rev >= 5) != (np_ >= 5):
        return "Mixed"
    return "In Line"


def build_frames() -> dict:
    cfg = config.load()
    u = universe.load()
    s = scan.latest()
    ind = indices.load_industry() if indices.INDUSTRY_FILE.exists() else pd.DataFrame(columns=["isin", "industry"])
    sec = sectors.analyse(indices.load(), sectors.breadth(s, ind) if s is not None else None)
    hold, detail = review.analyse()
    review.log_actions(hold)
    append_snapshot(hold)
    annual, quarterly = fundamentals.load()
    now = dt.datetime.now().isoformat(timespec="seconds")
    industry_of = ind.set_index("isin")["industry"].to_dict()
    sector_of_industry = sec.dropna(subset=["industry"]).set_index("industry")
    names = u.set_index("stock_id")["company_name"].to_dict()
    fin_ids = {i for i, v in industry_of.items() if v == "Financial Services"}
    fa, fq, growth = _financial_frames(annual, quarterly, names, fin_ids)
    F = {}

    sec_out = sec.copy()
    sec_out["updated"] = sec_out["as_of"]
    F["Sector_Analysis"] = fit(sec_out, "Sector_Analysis", {
        "Sector_ID": "sector_id", "Sector_Name": "sector_name", "Industry": "industry", "Sector_Index": "sector_index",
        "Current_Index_Value": "index_value", "1W_Return_%": "ret_1w", "1M_Return_%": "ret_1m", "3M_Return_%": "ret_3m",
        "6M_Return_%": "ret_6m", "1Y_Return_%": "ret_1y", "50_DMA": "dma_50", "200_DMA": "dma_200",
        "Relative_Strength_Nifty50": "rs_n50_3m", "Relative_Strength_Nifty500": "rs_n500_3m",
        "Market_Breadth_%": "breadth_pct", "Advancing_Stocks": "advancing", "Declining_Stocks": "declining",
        "New_52W_Highs": "new_52w_highs", "Sector_Score": "momentum_score_of_45", "Sector_Rank": "sector_rank",
        "Sector_Classification": "classification", "Last_Updated": "updated"})

    m = (s if s is not None else pd.DataFrame(columns=["stock_id"])).copy()
    if len(m):
        m["industry"] = m["isin"].map(industry_of)
        m["sector_name"] = m["industry"].map(lambda i: sector_of_industry.loc[i, "sector_name"] if i in sector_of_industry.index else None)
        m["sector_id"] = m["industry"].map(lambda i: sector_of_industry.loc[i, "sector_id"] if i in sector_of_industry.index else None)
        m["sector_score"] = m["industry"].map(lambda i: sector_of_industry.loc[i, "momentum_score_of_45"] if i in sector_of_industry.index else None)
        m["risk"] = m.apply(lambda r: "High (SME)" if str(r["sme_flag"]) == "True" else
                            "High (illiquid)" if r.get("liquidity_status") == "Illiquid" else
                            "Not rated (no financials)", axis=1)
        m["support"] = m["dma_50"]
        m["updated"] = m["scan_date"]
    screened = m[m["screening_status"] == "Screened"] if len(m) else m
    ranked = screened.dropna(subset=["sector_name"]).copy() if len(screened) else screened
    if len(ranked):
        ranked["rank_in_sector"] = ranked.groupby("sector_name")["technical_score"].rank(ascending=False, method="min")
        ranked = ranked.sort_values(["sector_name", "rank_in_sector"])
    F["Sector_Stock_Ranking"] = fit(ranked, "Sector_Stock_Ranking", {
        "Sector_ID": "sector_id", "Sector_Name": "sector_name", "Stock_ID": "stock_id", "Company_Name": "company_name",
        "NSE_Symbol": "nse_symbol", "BSE_Code": "bse_code", "Current_Price": "close", "Technical_Score": "technical_score",
        "Sector_Score": "sector_score", "Sector_Rank": "rank_in_sector", "Risk_Rating": "risk"})

    uu = u.copy()
    uu["industry"] = uu["isin"].map(industry_of)
    uu["sector"] = uu["industry"].map(lambda i: sector_of_industry.loc[i, "sector_name"] if i in sector_of_industry.index else None)
    uu["sector_id"] = uu["industry"].map(lambda i: sector_of_industry.loc[i, "sector_id"] if i in sector_of_industry.index else None)
    liq = m.set_index("stock_id")["liquidity_status"].to_dict() if len(m) else {}
    uu["liquidity"] = uu["stock_id"].map(liq)
    uu["status"] = "Listed (seen in exchange files)"
    F["NSE_BSE_Universe"] = fit(uu, "NSE_BSE_Universe", {
        "Stock_ID": "stock_id", "ISIN": "isin", "Company_Name": "company_name", "NSE_Symbol": "nse_symbol",
        "BSE_Code": "bse_code", "Exchange": "exchange", "Sector_ID": "sector_id", "Sector": "sector",
        "Industry": "industry", "Listing_Date": "listing_date", "Listing_Status": "status", "SME_Flag": "sme_flag",
        "Liquidity_Status": "liquidity", "Security_Master_Source": "security_master_source",
        "Last_Verified": "last_verified"})

    F["Master_Stock_List"] = fit(m, "Master_Stock_List", {
        "Stock_ID": "stock_id", "ISIN": "isin", "Company_Name": "company_name", "NSE_Symbol": "nse_symbol",
        "BSE_Code": "bse_code", "Sector_ID": "sector_id", "Sector_Name": "sector_name", "Industry": "industry",
        "Current_Price": "close", "Daily_Change_%": "chg_1d_pct", "52W_High": "high_52w", "52W_Low": "low_52w",
        "Technical_Score": "technical_score", "Risk_Rating": "risk", "Last_Updated": "updated"},
        {"Data_Source": SOURCES["prices"][0]})

    F["Financial_Annual"] = fit(fa, "Financial_Annual", {
        "Stock_ID": "stock_id", "Company_Name": "company_name", "Financial_Year": "period_end", "Revenue": "revenue",
        "Operating_Profit": "operating_profit", "OPM_%": "opm_pct", "EBITDA": "ebitda",
        "EBITDA_Margin_%": "ebitda_margin_pct", "Depreciation": "depreciation", "Interest_Expense": "interest",
        "PBT": "pbt", "Net_Profit": "net_profit", "EPS": "eps", "Total_Assets": "total_assets",
        "Total_Equity": "total_equity", "Total_Debt": "total_debt", "Cash": "cash",
        "Operating_Cash_Flow": "operating_cash_flow", "Investing_Cash_Flow": "investing_cash_flow",
        "Financing_Cash_Flow": "financing_cash_flow", "ROE_%": "roe_pct", "ROCE_%": "roce_pct",
        "Debt_to_Equity": "debt_to_equity", "Interest_Coverage": "interest_coverage", "Source": "source",
        "Reporting_Date": "period_end"})
    q_map = {"Stock_ID": "stock_id", "Company_Name": "company_name", "Financial_Year": "financial_year",
             "Quarter": "quarter", "Revenue": "revenue", "Revenue_Previous_Quarter": "revenue_prev_q",
             "Revenue_Previous_Year": "revenue_prev_y", "Revenue_Growth_QoQ_%": "revenue_qoq_pct",
             "Revenue_Growth_YoY_%": "revenue_yoy_pct", "Operating_Profit": "operating_profit", "OPM_%": "opm_pct",
             "Previous_Quarter_OPM_%": "opm_pct_prev_q", "Previous_Year_OPM_%": "opm_pct_prev_y",
             "OPM_Change_QoQ": "opm_change_qoq_pp", "OPM_Change_YoY": "opm_change_yoy_pp", "EBITDA": "ebitda",
             "Net_Profit": "net_profit", "Previous_Year_Net_Profit": "net_profit_prev_y",
             "Net_Profit_Growth_YoY_%": "net_profit_yoy_pct", "EPS": "eps", "Previous_Year_EPS": "eps_prev_y",
             "EPS_Growth_YoY_%": "eps_yoy_pct", "Result_Date": "period_end", "Source": "source"}
    F["Financial_Quarterly"] = fit(fq, "Financial_Quarterly", q_map)
    held_ids = set(hold["stock_id"])
    fq_held = fq[fq["stock_id"].isin(held_ids)] if len(fq) else fq
    F["Quarterly_Results_Review"] = fit(fq_held, "Quarterly_Results_Review", {
        "Stock_ID": "stock_id", "Company_Name": "company_name", "Quarter": "period_end", "Result_Date": "period_end",
        "Revenue": "revenue", "Revenue_Growth": "revenue_yoy_pct", "Operating_Profit": "operating_profit",
        "OPM": "opm_pct", "OPM_Change": "opm_change_yoy_pp", "EBITDA": "ebitda", "Net_Profit": "net_profit",
        "Net_Profit_Growth": "net_profit_yoy_pct", "EPS": "eps", "EPS_Growth": "eps_yoy_pct",
        "Result_Classification": "classification"}, {"Source_URL": "https://www.screener.in"})

    if len(growth):
        growth["sector"] = growth["stock_id"].map(industry_of)
    F["OPM_EPS_Profit_Growth"] = fit(growth, "OPM_EPS_Profit_Growth", {
        "Stock_ID": "stock_id", "Company_Name": "company_name", "Sector": "sector", "Latest_OPM": "q_opm_pct",
        "Previous_Quarter_OPM": "q_opm_prev_pct", "Previous_Year_OPM": "q_opm_year_ago_pct",
        "OPM_Improvement_QoQ": "q_opm_change_qoq_pp", "OPM_Improvement_YoY": "q_opm_change_yoy_pp",
        "Consecutive_OPM_Rising_Quarters": "consecutive_opm_rising_quarters", "Latest_EPS": "eps",
        "Previous_Year_EPS": "eps_prev", "EPS_Growth_%": "eps_growth_pct", "EPS_CAGR_3Y": "eps_cagr_3y",
        "EPS_CAGR_5Y": "eps_cagr_5y", "Latest_Net_Profit": "net_profit", "Previous_Year_Net_Profit": "np_prev",
        "Net_Profit_Growth_%": "net_profit_growth_pct", "Net_Profit_CAGR_3Y": "net_profit_cagr_3y",
        "Net_Profit_CAGR_5Y": "net_profit_cagr_5y", "Revenue_Growth_%": "revenue_growth_pct",
        "Operating_Cash_Flow": "operating_cash_flow", "OPM_Trend": "opm_trend", "EPS_Trend": "eps_trend",
        "Net_Profit_Trend": "np_trend", "Growth_Classification": "growth_class", "Growth_Score": "growth_score"})

    fund_rows, multi, compare, risk = [], [], [], []
    for r in hold.to_dict("records"):
        d = detail[r["stock_id"]]
        mt, sc, flags = d["metrics"] or {}, d["score"], d["red_flags"] or []
        p = sc["parts"] if sc else {}
        base = {"stock_id": r["stock_id"], "company_name": r["company_name"], "sector": d["industry"]}
        if sc:
            fs = sc["fundamental_score"]
            fund_rows.append({**base, "rev": p["revenue_growth"], "opm": p["opm_improvement"], "eps": p["eps_growth"],
                              "np": p["net_profit_growth"], "roe": fc.ladder(mt.get("roe_pct"), fundamentals.RETURN_STEPS),
                              "roce": fc.ladder(mt.get("roce_pct"), fundamentals.RETURN_STEPS),
                              "debtcf": p["debt_cash_flow"], "val": p["valuation_governance"], "fs": fs,
                              "quality": "Strong" if fs >= 65 else "Average" if fs >= 40 else "Weak",
                              "valuation": f"P/E {sc['pe']:.1f}" if fc.ok(sc["pe"]) else "N/A",
                              "flags": len(flags), "conclusion": d["decision"]["action"]})
        compare.append({**base, "rev_g": mt.get("revenue_growth_pct"), "opm": mt.get("opm_pct"),
                        "opm_g": mt.get("opm_change_yoy_pp"), "eps": mt.get("eps"), "eps_g": mt.get("eps_growth_pct"),
                        "np": mt.get("net_profit"), "np_g": mt.get("net_profit_growth_pct"), "roe": mt.get("roe_pct"),
                        "roce": mt.get("roce_pct"), "de": mt.get("debt_to_equity"), "pe": sc["pe"] if sc else None,
                        "fs": r["fundamental_score"], "ts": r["technical_score"], "os": r["overall_score"]})
        weight = r.get("weight_pct")
        tech_risk = "High" if r["trend"] == "Downtrend" else "Low" if r["trend"] == "Uptrend" else "Medium"
        risk.append({**base, "fin": ("High" if len(flags) >= 3 else "Medium" if flags else "Low") if sc else "Not assessed",
                     "debt": ("High" if fc.ok(mt.get("debt_to_equity")) and mt["debt_to_equity"] > 1 else "Low")
                     if fc.ok(mt.get("debt_to_equity")) else "Not assessed",
                     "tech": tech_risk, "flags": "; ".join(flags) if flags else ("None found" if sc else "Not assessed"),
                     "comment": f"Weight {weight:.1f}% of portfolio" if fc.ok(weight) else "", "updated": r.get("price_date")})
        if sc and sc["fundamental_score"] >= (cfg["minimum_fundamental_score"] or 0) and len(flags) <= 1:
            multi.append({**base, "price": r.get("close"), **{k: mt.get(k) for k in mt}, "fs": sc["fundamental_score"],
                          "ts": r["technical_score"], "os": sc["overall_score"], "risks": "; ".join(flags),
                          "status": "Screened on stored financials; not a full research review"})
    F["Fundamental_Analysis"] = fit(pd.DataFrame(fund_rows), "Fundamental_Analysis", {
        "Stock_ID": "stock_id", "Company_Name": "company_name", "Sector": "sector", "Revenue_Growth_Score": "rev",
        "OPM_Score": "opm", "EPS_Score": "eps", "Net_Profit_Score": "np", "ROE_Score": "roe", "ROCE_Score": "roce",
        "Debt_Score": "debtcf", "Valuation_Score": "val", "Fundamental_Score": "fs", "Financial_Quality": "quality",
        "Valuation_Status": "valuation", "Red_Flag_Count": "flags", "Research_Conclusion": "conclusion"})
    F["Multibagger_Candidates"] = fit(pd.DataFrame(multi), "Multibagger_Candidates", {
        "Stock_ID": "stock_id", "Company_Name": "company_name", "Sector": "sector", "Current_Price": "price",
        "Revenue_CAGR_3Y": "revenue_cagr_3y", "Revenue_CAGR_5Y": "revenue_cagr_5y", "OPM_Growth": "opm_change_yoy_pp",
        "EPS_CAGR_3Y": "eps_cagr_3y", "EPS_CAGR_5Y": "eps_cagr_5y", "Net_Profit_CAGR_3Y": "net_profit_cagr_3y",
        "Net_Profit_CAGR_5Y": "net_profit_cagr_5y", "ROE": "roe_pct", "ROCE": "roce_pct",
        "Debt_to_Equity": "debt_to_equity", "Operating_Cash_Flow": "operating_cash_flow", "Fundamental_Score": "fs",
        "Technical_Score": "ts", "Overall_Score": "os", "Major_Risks": "risks", "Research_Status": "status"})
    F["Stock_Comparison"] = fit(pd.DataFrame(compare), "Stock_Comparison", {
        "Stock_ID": "stock_id", "Company_Name": "company_name", "Sector": "sector", "Revenue_Growth": "rev_g",
        "OPM": "opm", "OPM_Growth": "opm_g", "EPS": "eps", "EPS_Growth": "eps_g", "Net_Profit": "np",
        "Net_Profit_Growth": "np_g", "ROE": "roe", "ROCE": "roce", "Debt_to_Equity": "de", "PE": "pe",
        "Fundamental_Score": "fs", "Technical_Score": "ts", "Overall_Score": "os"})
    F["Risk_Analysis"] = fit(pd.DataFrame(risk), "Risk_Analysis", {
        "Stock_ID": "stock_id", "Company_Name": "company_name", "Sector": "sector", "Financial_Risk": "fin",
        "Debt_Risk": "debt", "Technical_Risk": "tech", "Major_Red_Flags": "flags", "Analyst_Comments": "comment",
        "Last_Updated": "updated"})

    F["Technical_Analysis"] = fit(screened, "Technical_Analysis", {
        "Stock_ID": "stock_id", "Company_Name": "company_name", "Sector": "industry", "Current_Price": "close",
        "20_DMA": "dma_20", "50_DMA": "dma_50", "100_DMA": "dma_100", "200_DMA": "dma_200", "RSI_14": "rsi_14",
        "MACD": "macd", "ADX": "adx_14", "ATR": "atr_14", "Average_Volume_20D": "avg_volume_20",
        "Current_Volume": "volume", "Volume_Ratio": "volume_ratio", "Relative_Strength": "rs_percentile",
        "Support_Level": "support", "Resistance_Level": "high_52w", "Pattern_Detected": "pattern",
        "Breakout_Status": "breakout_status", "Technical_Score": "technical_score", "Last_Updated": "updated"})
    rb = m[m["pattern"] == "Rounding Bottom"].sort_values("rb_confidence", ascending=False) if len(m) and "pattern" in m else None
    F["Rounding_Bottom_Stocks"] = fit(rb, "Rounding_Bottom_Stocks", {
        "Stock_ID": "stock_id", "Company_Name": "company_name", "Sector": "industry", "Current_Price": "close",
        "Pattern_Formation_Date": "rb_formation_date", "Pattern_Duration": "rb_duration_days",
        "Pattern_Stage": "rb_stage", "Previous_Resistance": "rb_neckline", "Base_Low": "rb_base_low",
        "Neckline": "rb_neckline", "Breakout_Price": "rb_breakout_price",
        "Volume_Confirmation": "rb_volume_confirmation", "Retest_Status": "rb_retest_status",
        "Pattern_Confidence": "rb_confidence", "Potential_Measured_Target": "rb_measured_target",
        "Support_Level": "rb_neckline", "Invalidation_Level": "rb_invalidation_level",
        "Risk_Reward_Ratio": "rb_risk_reward", "Technical_Score": "technical_score", "Pattern_Status": "rb_stage"})
    F["Market_Wide_Scan"] = fit(m, "Market_Wide_Scan", {
        "Scan_Date": "scan_date", "Stock_ID": "stock_id", "Company_Name": "company_name", "NSE_Symbol": "nse_symbol",
        "BSE_Code": "bse_code", "Sector": "industry", "Current_Price": "close", "Technical_Score": "technical_score",
        "Sector_Score": "sector_score", "Pattern": "pattern", "Liquidity_Status": "liquidity_status",
        "Risk_Rating": "risk", "Screening_Status": "screening_status"})

    rankings = []
    def add(strategy, frame, score_col, reason, risk_text):
        for n, r in enumerate(frame.head(25).to_dict("records"), start=1):
            rankings.append({"date": r.get("scan_date"), "strategy": strategy, "rank": n, "stock_id": r.get("stock_id"),
                             "company_name": r.get("company_name"), "sector": r.get("industry"), "price": r.get("close"),
                             "score": r.get(score_col), "reason": reason(r), "risk": risk_text,
                             "quality": "Price data only", "source": SOURCES["prices"][0]})
    if len(screened):
        add("Technical breakouts", screened[screened["breakout_status"].isin(["New 52W high on volume", "At 52W high"])]
            .sort_values("technical_score", ascending=False), "technical_score",
            lambda r: r["breakout_status"], "Breakouts fail often; no financial check done")
        add("Highest technical score", screened.sort_values("technical_score", ascending=False), "technical_score",
            lambda r: f"{r['trend']}; 6M return {r['chg_6m_pct']:.0f}%" if fc.ok(r.get("chg_6m_pct")) else r["trend"],
            "Price strength only; no financial check done")
        if rb is not None and len(rb):
            add("Rounding Bottom", rb, "rb_confidence", lambda r: f"Stage: {r['rb_stage']}", "Pattern describes the past; long bases need long history")
        if "pattern_confidence" in screened:
            near = screened[screened["pattern_status"].isin(["Breakout", "Near Breakout"]) & (screened["pattern"] != "Rounding Bottom")]
            add("Chart patterns at or near breakout", near.sort_values(["pattern_confidence", "technical_score"], ascending=False),
                "pattern_confidence", lambda r: f"{r['pattern']} ({r['pattern_status']}), level {r['pattern_level']:,.2f}",
                "Rule-based shape detection; patterns fail often; no financial check done")
    for n, r in enumerate(sec.dropna(subset=["momentum_score_of_45"]).head(10).to_dict("records"), start=1):
        rankings.append({"date": r["as_of"], "strategy": "Strongest sectors", "rank": n, "company_name": r["sector_name"],
                         "sector": r["sector_name"], "price": r["index_value"], "score": r["momentum_score_of_45"],
                         "reason": r["classification"], "risk": "Score out of 45: momentum, relative strength, breadth only",
                         "quality": "Index data only", "source": SOURCES["indices"][0]})
    F["Market_Top_Rankings"] = fit(pd.DataFrame(rankings), "Market_Top_Rankings", {
        "Ranking_Date": "date", "Strategy_Name": "strategy", "Rank": "rank", "Stock_ID": "stock_id",
        "Company_Name": "company_name", "Sector": "sector", "Current_Price": "price", "Research_Score": "score",
        "Main_Reason": "reason", "Key_Risk": "risk", "Data_Quality": "quality", "Source": "source"})

    peers = []
    for r in hold.to_dict("records"):
        industry = industry_of.get(r["isin"])
        if not industry or not len(screened):
            continue
        group = screened[(screened["industry"] == industry) & (screened["stock_id"] != r["stock_id"])] \
            .sort_values("technical_score", ascending=False).head(3)
        for p in group.to_dict("records"):
            mine = r.get("technical_score")
            peers.append({"stock_id": r["stock_id"], "company": r["company_name"], "sector": industry,
                          "peer_id": p["stock_id"], "peer": p["company_name"], "ts": p["technical_score"],
                          "conclusion": (f"Peer technical score {p['technical_score']:.0f} against {mine:.0f} for the holding. "
                                         if fc.ok(mine) else "") + "Price comparison only; peer financials not loaded, "
                                         "so this does not support a switch."})
    F["Portfolio_Peer_Comparison"] = fit(pd.DataFrame(peers), "Portfolio_Peer_Comparison", {
        "Stock_ID": "stock_id", "Portfolio_Company": "company", "Sector": "sector", "Peer_Stock_ID": "peer_id",
        "Peer_Company": "peer", "Technical_Score": "ts", "Comparison_Conclusion": "conclusion"})

    h = hold.copy()
    from . import ai as _ai
    _rev = _ai.load_all()
    h["thesis"] = h["supplied_symbol"].map(lambda s: (
        f"AI view {_rev[s]['reviewed_on']}: {_rev[s]['action']} ({_rev[s]['confidence']} confidence). {_rev[s]['summary']}"
        if s in _rev else ""))
    F["Portfolio_Holdings"] = fit(h, "Portfolio_Holdings", {
        "Stock_ID": "stock_id", "Company_Name": "company_name", "NSE_Symbol": "nse_symbol", "BSE_Code": "bse_code",
        "ISIN": "isin", "Sector": "sector", "Quantity": "quantity", "Average_Cost": "average_cost",
        "Initial_Invested_Value": "invested", "Latest_Price": "close", "Current_Market_Value": "market_value",
        "Unrealized_PL": "unrealized_pl", "Unrealized_Return_%": "unrealized_return_pct",
        "Portfolio_Weight_%": "weight_pct", "Fundamental_Score": "fundamental_score",
        "Technical_Score": "technical_score", "Recommended_Action": "recommended_action",
        "Investment_Thesis": "thesis", "Last_Reviewed": "price_date"})
    snaps = pd.read_csv(SNAPSHOT_FILE) if SNAPSHOT_FILE.exists() else None
    F["Portfolio_Daily_Snapshot"] = fit(snaps, "Portfolio_Daily_Snapshot", {
        "Snapshot_Date": "snapshot_date", "Stock_ID": "stock_id", "Quantity": "quantity",
        "Closing_Price": "closing_price", "Market_Value": "market_value", "Daily_Change_%": "daily_change_pct",
        "Unrealized_PL": "unrealized_pl", "Fundamental_Score": "fundamental_score",
        "Technical_Score": "technical_score", "Action": "action", "Data_Source": "data_source"})
    log = pd.read_csv(review.ACTION_LOG) if review.ACTION_LOG.exists() else None
    F["Portfolio_Action_Log"] = fit(log, "Portfolio_Action_Log", {
        "Action_ID": "action_id", "Date": "date", "Stock_ID": "stock_id", "Company_Name": "company_name",
        "Action_Type": "action_type", "Existing_Quantity": "existing_quantity", "Reason": "reason",
        "Review_Status": "review_status", "User_Executed": "user_executed",
        "Actual_Execution_Price": "actual_execution_price", "Outcome": "outcome"},
        {"Evidence_Source": "Rule-based engine on stored data"})

    alerts = []
    for r in hold.to_dict("records"):
        def alert(kind, text, severity, current=None):
            alerts.append({"id": f"ALT-{r['price_date']}-{r['supplied_symbol']}-{len(alerts)}", "stock_id": r["stock_id"],
                           "company_name": r["company_name"], "date": r["price_date"], "type": kind, "current": current,
                           "text": text, "severity": severity, "source": "Calculated from exchange prices", "status": "Open"})
        if fc.ok(r.get("rsi_14")) and r["rsi_14"] >= 75:
            alert("RSI above 75", "Price is stretched on the 14-day RSI", "Info", r["rsi_14"])
        if fc.ok(r.get("rsi_14")) and r["rsi_14"] <= 30:
            alert("RSI below 30", "Price is oversold on the 14-day RSI", "Info", r["rsi_14"])
        if r["trend"] == "Downtrend":
            alert("Downtrend", "Close below the 50-day average, which is below the 200-day average", "Warning", r.get("close"))
        if fc.ok(r.get("high_52w")) and r["close"] >= r["high_52w"] * 0.999:
            alert("52-week high", "Closed at a 52-week high", "Info", r["close"])
        if fc.ok(r.get("weight_pct")) and r["weight_pct"] >= 10:
            alert("Concentration", f"Holding is {r['weight_pct']:.1f}% of the portfolio", "Warning", r["weight_pct"])
    F["Stock_Alerts"] = fit(pd.DataFrame(alerts), "Stock_Alerts", {
        "Alert_ID": "id", "Stock_ID": "stock_id", "Company_Name": "company_name", "Alert_Date": "date",
        "Alert_Type": "type", "Current_Value": "current", "Alert_Description": "text", "Severity": "severity",
        "Source": "source", "Alert_Status": "status"})

    hist = pd.read_csv(scan.HISTORY_FILE) if scan.HISTORY_FILE.exists() else None
    if hist is not None:
        hist["rejected"] = hist["total_eligible"] - hist["screened"]
        hist["coverage"] = (hist["total_eligible"] - hist["no_price"]) / hist["total_eligible"] * 100
        hist["missing_fin"] = hist["total_eligible"] - annual["stock_id"].nunique() if len(annual) else hist["total_eligible"]
        hist["deep"] = annual["stock_id"].nunique() if len(annual) else 0
        hist["unique"] = len(u)
        hist["excluded"] = len(u) - hist["total_eligible"]
    F["Scan_History"] = fit(hist, "Scan_History", {
        "Scan_ID": "scan_id", "Scan_Date": "scan_date", "Scan_Time": "run_at", "Scanner_Name": "scanner_name",
        "Exchange": "exchange", "Total_Stocks_Scanned": "total_eligible", "Stocks_Selected": "screened",
        "Stocks_Rejected": "rejected", "Scan_Status": "scan_status", "Duration": "duration_s",
        "Data_Freshness": "scan_date"})
    F["Market_Coverage_Log"] = fit(hist, "Market_Coverage_Log", {
        "Scan_ID": "scan_id", "Date": "scan_date", "Unique_Companies": "unique", "Successfully_Scanned": "screened",
        "Missing_Financial_Data": "missing_fin", "Stale_Price_Data": "no_price", "Excluded_Securities": "excluded",
        "Shortlisted_Stocks": "rounding_bottoms", "Deep_Research_Stocks": "deep", "Coverage_%": "coverage",
        "Scan_Status": "scan_status", "Last_Updated": "run_at"})

    price_dates = hold["price_date"].dropna()
    F["Data_Source_Log"] = fit(pd.DataFrame([
        {"id": f"SRC-{n}", "metric": name, "source": v[0], "url": v[1], "at": now, "freq": v[2],
         "status": "Loaded" if loaded else "Not loaded", "quality": quality, "remark": remark}
        for n, (name, v, loaded, quality, remark) in enumerate([
            ("Daily prices", SOURCES["prices"], True, "Official exchange file",
             f"Latest {price_dates.max() if len(price_dates) else 'n/a'}; not split-adjusted at source, adjustment inferred"),
            ("Security universe", SOURCES["universe"], True, "Official exchange file", f"{len(u)} ISINs"),
            ("Index closes", SOURCES["indices"], True, "Official exchange file", ""),
            ("Industry classification", SOURCES["industry"], len(ind) > 0, "Official index list", f"{len(ind)} companies only"),
            ("Financial statements", SOURCES["fundamentals"], len(annual) > 0, "Third-party compilation; verify against filings",
             f"{annual['stock_id'].nunique() if len(annual) else 0} companies imported"),
            ("Portfolio baseline", SOURCES["portfolio"], True, "User supplied", "Snapshot date not supplied"),
        ], start=1)]), "Data_Source_Log", {
        "Record_ID": "id", "Metric_Name": "metric", "Source_Name": "source", "Source_URL": "url",
        "Retrieval_Timestamp": "at", "Last_Verified": "at", "Data_Frequency": "freq", "Data_Status": "status",
        "Data_Quality": "quality", "Remarks": "remark"})

    notes = {"maximum_stock_allocation_pct": "Leave blank to switch the concentration rule off",
             "available_capital": "Not assumed. Position sizing needs this", "risk_tolerance": "Low, Medium or High",
             "excluded_sectors": "Comma-separated"}
    F["Configuration"] = pd.DataFrame([{"Parameter": k, "Value": ", ".join(v) if isinstance(v, list) else v,
                                        "Notes": notes.get(k, "")} for k, v in cfg.items()])
    wl = pd.read_csv(WATCHLIST_FILE, dtype=object) if WATCHLIST_FILE.exists() else None
    F["Watchlist"] = wl.reindex(columns=SCHEMA["Watchlist"]) if wl is not None else fit(None, "Watchlist", {})
    for name in NOT_BUILT:
        F[name] = fit(None, name, {})
    F["Order_Book_Analysis"], F["Concall_Analysis"] = _document_frames(u, industry_of)
    F["Historical_Backtesting"] = _backtest_frame(u)

    # AI reviews (web research with source links): news, concall summaries and the thesis text.
    from . import ai
    reviews = ai.load_all()
    sector_of = hold.set_index("supplied_symbol")["sector"].to_dict()
    news = ai.news_table(reviews)
    if len(news):
        news = news.sort_values("date", ascending=False, na_position="last").reset_index(drop=True)
        news["id"] = [f"NEWS-{i:04d}" for i in range(1, len(news) + 1)]
        news["sector"] = news["symbol"].map(sector_of)
        news["verification"] = "Found by AI web search on " + news["found_on"].astype(str) + "; open the link to verify"
    F["News_Announcements"] = fit(news, "News_Announcements", {
        "News_ID": "id", "Stock_ID": "stock_id", "Company_Name": "company_name", "Sector": "sector",
        "Publication_Date": "date", "Event_Date": "date", "Announcement_Type": "type", "Headline": "headline",
        "Business_Impact": "impact", "Source_Name": "source_name", "Source_URL": "source_url",
        "Verification_Status": "verification"})
    SHEET_NOTES["News_Announcements"] = (
        "Found by the AI review through web search (ai-review). Each row has its source link; items without a link "
        "were dropped. Not an official feed, so it can miss things. Verify before relying on it." if len(news) else
        "Empty: no AI review has been run yet. Run: python -m stockintel ai-review")
    calls = pd.DataFrame([{
        "stock_id": r.get("stock_id"), "company_name": r.get("company_name"), "quarter": r["concall"].get("quarter"),
        "date": r["concall"].get("date"),
        "topic": f"Call summary (AI web research; source: {r['concall'].get('source_type') or 'written report of the call'})",
        "statement": " | ".join(r["concall"].get("highlights") or []),
        "guidance": r["concall"].get("growth_guidance") or r["concall"].get("guidance"),
        "revenue": r["concall"].get("growth_guidance"), "margin": r["concall"].get("margin_guidance"),
        "capex": r["concall"].get("capex_expansion"),
        "orders": r["concall"].get("order_book"),
        "risks": r["concall"].get("key_risk") or r["concall"].get("risks_mentioned"),
        "impact": " ".join(x for x in [r["concall"].get("key_takeaway"),
                                       f"AI view: {r['action']} ({r['confidence']} confidence)"] if x),
        "url": r["concall"].get("source_url")}
        for r in reviews.values() if r.get("concall")])
    final_actions = ai.final_actions(reviews)
    finals = pd.DataFrame([{
        "stock_id": r.get("stock_id"), "company_name": r.get("company_name"), "date": r.get("reviewed_on"),
        "topic": "Final view: conclusion, order book and future growth (AI web research)",
        "statement": r["final_view"].get("conclusion"), "orders": r["final_view"].get("order_book"),
        "revenue": r["final_view"].get("future_growth"),
        "impact": f"Final AI action: {final_actions.get(s, r['action'])}",
        "url": r["final_view"].get("future_growth_source_url") or r["final_view"].get("order_book_source_url")}
        for s, r in reviews.items() if r.get("final_view")])
    calls = pd.concat([calls, finals], ignore_index=True) if len(finals) else calls
    ai_orders = pd.DataFrame([{
        "stock_id": r.get("stock_id"), "company_name": r.get("company_name"), "sector": sector_of.get(s),
        "as_of": r["final_view"].get("order_book_as_of"),
        "note": r["final_view"]["order_book"] + " [text from AI web research; amounts are not split into columns]",
        "source": r["final_view"]["order_book_source_url"]}
        for s, r in reviews.items()
        if (r.get("final_view") or {}).get("order_book_source_url")
        and not str(r["final_view"].get("order_book") or "").lower().startswith(ai.NO_SOURCE_NEEDED)])
    if len(ai_orders):
        rows = fit(ai_orders, "Order_Book_Analysis", {
            "Stock_ID": "stock_id", "Company_Name": "company_name", "Sector": "sector", "Order_Book_As_Of": "as_of",
            "Management_Guidance": "note", "Source": "source"})
        F["Order_Book_Analysis"] = pd.concat([F["Order_Book_Analysis"], rows], ignore_index=True) \
            if len(F["Order_Book_Analysis"]) else rows
        SHEET_NOTES["Order_Book_Analysis"] = (
            "Rows with only text in Management_Guidance come from the AI review's web research (link in Source): the "
            "order book as the source described it, not split into number columns. Rows with numbers come from "
            "documents you supplied. Confirmed orders only. Verify against the original. Order_Book_Score is not calculated.")
    if len(calls):
        ai_calls = fit(calls, "Concall_Analysis", {
            "Stock_ID": "stock_id", "Company_Name": "company_name", "Concall_Quarter": "quarter", "Call_Date": "date",
            "Discussion_Topic": "topic", "Management_Statement": "statement", "Guidance": "guidance",
            "Order_Book_Update": "orders", "Revenue_Outlook": "revenue", "Margin_Outlook": "margin",
            "Capex_Outlook": "capex", "Risk_Identified": "risks", "Investment_Impact": "impact",
            "Transcript_URL": "url"})
        F["Concall_Analysis"] = pd.concat([F["Concall_Analysis"], ai_calls], ignore_index=True) \
            if len(F["Concall_Analysis"]) else ai_calls
        SHEET_NOTES["Concall_Analysis"] = (
            "Rows marked 'AI web research' summarise what was found on the web about the call (link in "
            "Transcript_URL; the topic says whether it was the transcript or a written report). 'Final view' rows "
            "give the AI's conclusion, order book and future growth for the holding. No recording was listened to. "
            "Guidance is management's statement, not a fact. Other rows come from transcripts you supplied.")

    # Keep on Eye: timing shortlist from the scan, each researched by the AI on the web.
    from . import watch
    eye = watch.keep_on_eye_table()
    if len(eye):
        answers = watch.load_all()
        eye = eye.copy()
        eye["stock_id"] = eye["symbol"].map(lambda k: answers[k].get("stock_id"))
        eye["strategy"] = "Keep on Eye: AI research on the chart-timing shortlist"
        eye["date"] = eye["reviewed_on"]
        eye["reason"] = eye["verdict"] + " (" + eye["confidence"] + " confidence). Multibagger case: " + \
            eye["multibagger_potential"] + ". Valuation: " + eye["valuation"] + ". Timing: " + eye["timing"] + ". " + \
            eye["conclusion"].fillna("")
        eye["risk"] = eye["symbol"].map(lambda k: " | ".join(
            (answers[k].get("multibagger_case") or {}).get("what_could_break_it") or answers[k].get("reasons_against") or []))
        eye["quality"] = "AI opinion from public web pages; no financial statements loaded. A candidate, not a prediction"
        eye["src"] = eye["valuation_source_url"].fillna("AI web research (see the app's Keep on Eye page for links)")
        eye_rows = fit(eye, "Market_Top_Rankings", {
            "Ranking_Date": "date", "Strategy_Name": "strategy", "Rank": "rank", "Stock_ID": "stock_id",
            "Company_Name": "company_name", "Sector": "industry", "Current_Price": "close",
            "Research_Score": "technical_score", "Main_Reason": "reason", "Key_Risk": "risk",
            "Data_Quality": "quality", "Source": "src"})
        F["Market_Top_Rankings"] = pd.concat([F["Market_Top_Rankings"], eye_rows], ignore_index=True) \
            if len(F["Market_Top_Rankings"]) else eye_rows
        cand = eye[(eye["verdict"] != "AVOID") & eye["multibagger_potential"].isin(["High", "Medium"])].copy()
        if len(cand):
            cand["risks"] = cand["symbol"].map(lambda k: " | ".join(
                (answers[k].get("multibagger_case") or {}).get("what_could_break_it") or []))
            cand["case"] = "AI judgement: " + cand["multibagger_potential"] + " potential. " + \
                cand["multibagger_why"].fillna("") + " Future growth: " + cand["future_growth"].fillna("Not found")
            cand["research"] = "AI web research candidate (" + cand["verdict"] + "); financial statements not loaded, " \
                "so no scores. Not a prediction: most candidates do not become multibaggers."
            rows = fit(cand, "Multibagger_Candidates", {
                "Stock_ID": "stock_id", "Company_Name": "company_name", "Sector": "industry", "Current_Price": "close",
                "Order_Book": "order_book", "Technical_Score": "technical_score", "Investment_Thesis": "case",
                "Major_Risks": "risks", "Research_Status": "research"})
            F["Multibagger_Candidates"] = pd.concat([F["Multibagger_Candidates"], rows], ignore_index=True) \
                if len(F["Multibagger_Candidates"]) else rows
            SHEET_NOTES["Multibagger_Candidates"] = (
                "Rows whose Research_Status starts 'AI web research candidate' come from the Keep on Eye list: the "
                "AI's judgement from public web pages, with no fundamental scores because financial statements are "
                "not loaded for them. Candidates to research, never a forecast or a promise of returns.")

    refresh = {"Portfolio": "Each review", "Financial": "On import", "Sector": "Daily", "Configuration": "User edit"}
    F["Data_Dictionary"] = pd.DataFrame([
        {"Sheet_Name": sheet, "Table_Name": f"tbl{sheet.replace('_', '')}", "Column_Name": col,
         "Description": col.replace("_", " ").replace("%", "percent").strip(),
         "Data_Type": "Number" if any(t in col for t in ("%", "Score", "Price", "Value", "Revenue", "Profit", "DMA",
                                                         "Quantity", "Cost", "Return", "Growth", "CAGR", "Ratio"))
         else "Date" if "Date" in col or col.startswith("Last_") else "Text",
         "Unit": "%" if "%" in col or "CAGR" in col else "Rs crore" if sheet.startswith("Financial") and col in
         ("Revenue", "Operating_Profit", "EBITDA", "Net_Profit", "Total_Debt", "Cash", "Total_Assets", "Total_Equity")
         else "Rs" if any(t in col for t in ("Price", "Cost", "Value", "DMA", "PL")) else "",
         "Calculation_Method": "See docs/CALCULATIONS.md" if any(t in col for t in ("Score", "Growth", "CAGR", "ROE", "ROCE", "OPM", "DMA", "RSI")) else "",
         "Data_Source": "Not available yet" if sheet in NOT_BUILT else "Stored data files",
         "Refresh_Frequency": next((v for k, v in refresh.items() if sheet.startswith(k)), "Each excel-update"),
         "Mandatory_or_Optional": "Mandatory" if col in ("Stock_ID", "ISIN", "Company_Name") else "Optional"}
        for sheet in ORDER[1:] for col in SCHEMA[sheet] if sheet != "Data_Dictionary"])

    summ = review.summary(hold)
    F["_dashboard"] = {
        "Generated": now, "Prices as of (exchange close)": ", ".join(summ["price_dates"]),
        "Total securities in universe": len(u), "Eligible equities scanned": len(m),
        "Scored (liquid, 200+ days history)": len(screened),
        "Portfolio value": summ["market_value"], "Total invested": summ["invested"],
        "Overall P&L": summ["unrealized_pl"], "P&L on latest trading day": summ["day_pl"],
        "Companies with financial statements loaded": annual["stock_id"].nunique() if len(annual) else 0,
        "Strong fundamental stocks (holdings, score 65+)": int((hold["fundamental_score"] >= 65).sum()),
        "Increasing OPM stocks": int((growth["q_opm_change_yoy_pp"] > 0).sum()) if len(growth) and "q_opm_change_yoy_pp" in growth else 0,
        "Increasing EPS stocks": int((growth["eps_growth_pct"] > 0).sum()) if len(growth) else 0,
        "Increasing net profit stocks": int((growth["net_profit_growth_pct"] > 0).sum()) if len(growth) else 0,
        "Strong order-book stocks": "Not available (no order-book data)",
        "Rounding Bottom candidates": 0 if rb is None else len(rb),
        "Top sector by momentum": sec["sector_name"].iloc[0] if len(sec) else "",
        "Holdings in a downtrend": int((hold["trend"] == "Downtrend").sum()),
        "Holdings awaiting financial statements (WAIT)": int((hold["recommended_action"] == "WAIT").sum()),
    }
    return F


# ---- writing ----------------------------------------------------------------------

MONEY_WORDS = ("Price", "Value", "Cost", "_PL", "DMA", "High", "Low", "Neckline", "Target", "Level", "Revenue",
               "Profit", "EBITDA", "Debt", "Cash", "Assets", "Equity", "PBT", "Depreciation", "Interest_Expense",
               "Resistance", "ATR", "EPS", "Index_Value")
SIGNED_WORDS = ("Growth", "Change", "Return", "_PL", "Improvement", "Relative_Strength_Nifty")
ACTION_COLOURS = {"ADD": "#C6EFCE", "ADD ON CORRECTION": "#C6EFCE", "STRONG BUY CANDIDATE": "#C6EFCE",
                  "HOLD": "#DDEBF7", "WAIT": "#DDEBF7", "HOLD WITH CAUTION": "#FFEB9C",
                  "PARTIAL PROFIT BOOKING": "#FFEB9C", "REDUCE": "#FFC7CE", "EXIT": "#FFC7CE"}
PORTFOLIO_FORMULAS = {
    "Initial_Invested_Value": "=[@Quantity]*[@[Average_Cost]]",
    "Current_Market_Value": "=[@Quantity]*[@[Latest_Price]]",
    "Unrealized_PL": "=[@[Current_Market_Value]]-[@[Initial_Invested_Value]]",
    "Unrealized_Return_%": '=IF([@[Initial_Invested_Value]]>0,[@[Unrealized_PL]]/[@[Initial_Invested_Value]]*100,"N/A")',
    "Portfolio_Weight_%": "=[@[Current_Market_Value]]/SUM([Current_Market_Value])*100",
}


def _write_table(book, name: str, df: pd.DataFrame, formats: dict, formulas: dict | None = None):
    ws = book.add_worksheet(name)
    start = 0
    note = NOT_BUILT.get(name) or SHEET_NOTES.get(name)
    if note:
        ws.write(0, 0, note, formats["note"])
        start = 2
    data = df.astype(object).where(df.notna(), None)
    data = data.apply(lambda col: col.map(lambda v: ("Yes" if v else "No") if isinstance(v, (bool, np.bool_)) else v))
    columns = []
    for i, col in enumerate(data.columns):
        kind = "pct" if "%" in col else "money" if any(w in col for w in MONEY_WORDS) and "Score" not in col \
            else "num" if any(w in col for w in ("Score", "Ratio", "RSI", "MACD", "ADX", "CAGR", "ROE", "ROCE", "OPM",
                                                 "Debt_to_Equity", "Confidence", "Coverage", "Rank")) else "text"
        spec = {"header": col, "format": formats[kind]}
        if formulas and col in formulas:
            spec["formula"] = formulas[col]
        columns.append(spec)
        longest = max((len(str(v)) for v in data[col].head(300) if v is not None), default=0)
        ws.set_column(i, i, max(len(col) + 3, min(45, longest + 2)), formats["wrap"] if longest > 45 else formats[kind])
    rows = data.values.tolist()
    ws.add_table(start, 0, start + max(len(rows), 1), len(data.columns) - 1,
                 {"name": f"tbl{name.replace('_', '')}", "columns": columns, "data": rows, "style": "Table Style Medium 2"})
    ws.freeze_panes(start + 1, 2 if len(data.columns) > 3 else 0)
    last = start + max(len(rows), 1)
    for i, col in enumerate(data.columns):
        if any(w in col for w in SIGNED_WORDS):
            ws.conditional_format(start + 1, i, last, i, {"type": "cell", "criteria": ">", "value": 0, "format": formats["green"]})
            ws.conditional_format(start + 1, i, last, i, {"type": "cell", "criteria": "<", "value": 0, "format": formats["red"]})
        if col in ("Recommended_Action", "Action_Type", "Action", "Research_Conclusion"):
            for action, colour in ACTION_COLOURS.items():
                ws.conditional_format(start + 1, i, last, i, {"type": "cell", "criteria": "==", "value": f'"{action}"',
                                                               "format": book.add_format({"bg_color": colour})})
        if col in ("Sector_Classification", "Pattern_Stage"):
            for text, key in (("Strong Momentum", "green"), ("Improving", "green"), ("Breakout Confirmed", "green"),
                              ("Weakening", "yellow"), ("Downtrend", "red"), ("Failed Breakout", "red")):
                ws.conditional_format(start + 1, i, last, i, {"type": "cell", "criteria": "==", "value": f'"{text}"',
                                                               "format": formats[key]})
    return ws, list(data.columns), start, len(rows)


def write(frames: dict, path: Path = WORKBOOK) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    book = xlsxwriter.Workbook(str(path), {"nan_inf_to_errors": True})
    formats = {"money": book.add_format({"num_format": "₹#,##0.00"}), "pct": book.add_format({"num_format": "0.00"}),
               "num": book.add_format({"num_format": "0.00"}), "text": book.add_format({}),
               "wrap": book.add_format({"text_wrap": True, "valign": "top"}),
               "note": book.add_format({"italic": True, "font_color": "#7F6000"}),
               "green": book.add_format({"font_color": "#006100", "bg_color": "#C6EFCE"}),
               "red": book.add_format({"font_color": "#9C0006", "bg_color": "#FFC7CE"}),
               "yellow": book.add_format({"font_color": "#7F6000", "bg_color": "#FFEB9C"})}
    dash = book.add_worksheet("Dashboard")
    info = {}
    for name in ORDER[1:]:
        ws, headers, start, rows = _write_table(book, name, frames[name], formats,
                                                PORTFOLIO_FORMULAS if name == "Portfolio_Holdings" else None)
        info[name] = (ws, headers, start, rows)

    ws, headers, start, rows = info["Configuration"]
    unlocked = book.add_format({"locked": False, "bg_color": "#FFF2CC"})
    for r, value in enumerate(frames["Configuration"]["Value"], start=1):
        ws.write(r, 1, None if value is None or (isinstance(value, float) and pd.isna(value)) else value, unlocked)
    params = frames["Configuration"]["Parameter"].tolist()
    if "risk_tolerance" in params:
        ws.data_validation(params.index("risk_tolerance") + 1, 1, params.index("risk_tolerance") + 1, 1,
                           {"validate": "list", "source": ["Low", "Medium", "High"]})
    for p in ("maximum_stock_allocation_pct", "maximum_sector_allocation_pct", "portfolio_risk_limit_pct"):
        if p in params:
            ws.data_validation(params.index(p) + 1, 1, params.index(p) + 1, 1,
                               {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": 100,
                                "ignore_blank": True, "error_message": "Enter a percentage between 0 and 100"})
    ws.protect("", {"autofilter": True, "sort": True, "format_columns": True})
    ws, headers, start, rows = info["Portfolio_Action_Log"]
    if rows:
        col = headers.index("User_Executed")
        ws.data_validation(1, col, rows, col, {"validate": "list", "source": ["Yes", "No", "Partly"]})
    ws, headers, start, rows = info["Watchlist"]
    ws.data_validation(1, headers.index("Watchlist_Status"), 500, headers.index("Watchlist_Status"),
                       {"validate": "list", "source": ["Watching", "Ready", "Bought", "Dropped"]})

    title, bold = book.add_format({"bold": True, "font_size": 16}), book.add_format({"bold": True})
    dash.set_column(0, 0, 50)
    dash.set_column(1, 1, 30)
    dash.write(0, 0, "Indian Stock Market Intelligence", title)
    dash.write(1, 0, "Research support only. Scores are rankings, not probabilities. Nothing here is a guaranteed outcome.")
    for r, (label, value) in enumerate(frames["_dashboard"].items(), start=3):
        dash.write(r, 0, label, bold)
        money = isinstance(value, float)
        dash.write(r, 1, value, formats["money"] if money else None)

    def chart(kind, sheet, cat_col, val_col, title_text, cell, top=None, size=(620, 380)):
        ws_, headers_, start_, rows_ = info[sheet]
        n = min(rows_, top) if top else rows_
        if n < 1:
            return
        c = book.add_chart({"type": kind})
        ci, vi = headers_.index(cat_col), headers_.index(val_col)
        c.add_series({"name": title_text, "categories": [sheet, start_ + 1, ci, start_ + n, ci],
                      "values": [sheet, start_ + 1, vi, start_ + n, vi]})
        c.set_title({"name": title_text})
        c.set_legend({"none": True} if kind != "pie" else {"position": "right"})
        c.set_size({"width": size[0], "height": size[1]})
        dash.insert_chart(cell, c)

    chart("bar", "Sector_Analysis", "Sector_Name", "Sector_Score", "Sector momentum score (out of 45)", "D2", top=20, size=(620, 480))
    chart("pie", "Portfolio_Holdings", "Company_Name", "Current_Market_Value", "Portfolio allocation", "N2", size=(620, 480))
    chart("column", "Sector_Analysis", "Sector_Name", "3M_Return_%", "Sector 3-month return (%)", "D27", top=20)
    chart("bar", "Portfolio_Holdings", "Company_Name", "Technical_Score", "Holdings: technical score", "N27", size=(620, 620))
    if info["OPM_EPS_Profit_Growth"][3]:
        chart("column", "OPM_EPS_Profit_Growth", "Company_Name", "Net_Profit_Growth_%", "Net profit growth (%)", "D47")
    book.close()
    return path


EXPORTS = {
    "Sector_Wise_Stock_Research.xlsx": ["Sector_Analysis", "Sector_Stock_Ranking"],
    "Multibagger_Watchlist.xlsx": ["Multibagger_Candidates", "Watchlist", "Fundamental_Analysis"],
    "Rounding_Bottom_Screener.xlsx": ["Rounding_Bottom_Stocks", "Technical_Analysis"],
    "Financial_Growth_Analysis.xlsx": ["OPM_EPS_Profit_Growth", "Financial_Annual", "Financial_Quarterly"],
    "Order_Book_Research.xlsx": ["Order_Book_Analysis"],
    "Personal_Portfolio_Report.xlsx": ["Portfolio_Holdings", "Portfolio_Action_Log", "Portfolio_Daily_Snapshot",
                                       "Risk_Analysis", "Stock_Alerts", "Portfolio_Peer_Comparison",
                                       "Quarterly_Results_Review"],
}


def write_exports(frames: dict, folder: Path = OUTPUT_DIR) -> list[Path]:
    """Focused workbooks: the same frames as the main workbook, a subset of its sheets."""
    paths = []
    for file_name, sheets in EXPORTS.items():
        path = folder / file_name
        book = xlsxwriter.Workbook(str(path), {"nan_inf_to_errors": True})
        formats = {"money": book.add_format({"num_format": "₹#,##0.00"}), "pct": book.add_format({"num_format": "0.00"}),
                   "num": book.add_format({"num_format": "0.00"}), "text": book.add_format({}),
                   "wrap": book.add_format({"text_wrap": True, "valign": "top"}),
                   "note": book.add_format({"italic": True, "font_color": "#7F6000"}),
                   "green": book.add_format({"font_color": "#006100", "bg_color": "#C6EFCE"}),
                   "red": book.add_format({"font_color": "#9C0006", "bg_color": "#FFC7CE"}),
                   "yellow": book.add_format({"font_color": "#7F6000", "bg_color": "#FFEB9C"})}
        for s in sheets:
            _write_table(book, s, frames[s], formats, PORTFOLIO_FORMULAS if s == "Portfolio_Holdings" else None)
        book.close()
        paths.append(path)
    return paths


def update(path: Path = WORKBOOK) -> dict:
    """Back up, read the user's entries back, rebuild everything."""
    backup = None
    if path.exists():
        folder = path.parent / "backups"
        folder.mkdir(parents=True, exist_ok=True)
        backup = folder / f"{path.stem}_{dt.datetime.now():%Y%m%d_%H%M%S}.xlsx"
        shutil.copy2(path, backup)
        apply_read_back(read_back(path))
    frames = build_frames()
    write(frames, path)
    exports = write_exports(frames, path.parent)
    return {"workbook": path, "backup": backup, "exports": exports,
            "rows": {k: len(v) for k, v in frames.items() if isinstance(v, pd.DataFrame)}}

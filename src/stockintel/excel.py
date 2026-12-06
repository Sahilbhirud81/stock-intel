"""Personal_Portfolio_Report.xlsx, generated from the stored data (never edited by hand)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from . import portfolio

ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT / "output"

HOLDINGS_COLS = {
    "stock_id": "Stock_ID", "company_name": "Company_Name", "nse_symbol": "NSE_Symbol", "bse_code": "BSE_Code",
    "isin": "ISIN", "quantity": "Quantity", "average_cost": "Average_Cost", "invested": "Initial_Invested_Value",
    "close": "Latest_Price", "price_date": "Price_Date", "market_value": "Current_Market_Value",
    "unrealized_pl": "Unrealized_PL", "unrealized_return_pct": "Unrealized_Return_%",
    "weight_pct": "Portfolio_Weight_%", "chg_1d_pct": "Daily_Change_%", "trend": "Technical_Trend",
    "recommended_action": "Recommended_Action",
}
TECH_COLS = {
    "stock_id": "Stock_ID", "company_name": "Company_Name", "close": "Current_Price", "price_date": "Price_Date",
    "dma_20": "20_DMA", "dma_50": "50_DMA", "dma_100": "100_DMA", "dma_200": "200_DMA", "rsi_14": "RSI_14",
    "macd": "MACD", "macd_signal": "MACD_Signal", "adx_14": "ADX", "atr_14": "ATR",
    "avg_volume_20": "Average_Volume_20D", "volume": "Current_Volume", "volume_ratio": "Volume_Ratio",
    "high_52w": "52W_High", "low_52w": "52W_Low", "chg_1w_pct": "1W_Change_%", "chg_1m_pct": "1M_Change_%",
    "chg_1y_pct": "1Y_Change_%", "history_days": "History_Days", "adjustments_applied": "Split_Bonus_Adjustments",
    "trend": "Technical_Trend",
}
MONEY = {"Average_Cost", "Initial_Invested_Value", "Latest_Price", "Current_Market_Value", "Unrealized_PL",
         "Current_Price", "20_DMA", "50_DMA", "100_DMA", "200_DMA", "ATR", "52W_High", "52W_Low",
         "Calculated", "Broker", "Difference", "Allowed"}
WHOLE = {"Quantity", "Average_Volume_20D", "Current_Volume", "History_Days", "Split_Bonus_Adjustments"}


def _table(book, sheet_name: str, df: pd.DataFrame, table_name: str):
    ws = book.add_worksheet(sheet_name)
    fmt = {"money": book.add_format({"num_format": "₹#,##0.00"}),
           "pct": book.add_format({"num_format": "0.00"}),
           "int": book.add_format({"num_format": "#,##0"}),
           "num": book.add_format({"num_format": "0.00"}),
           "text": book.add_format({"text_wrap": False})}
    df = df.astype(object).where(df.notna(), None)
    columns = []
    for i, name in enumerate(df.columns):
        kind = "money" if name in MONEY else "int" if name in WHOLE else "pct" if name.endswith("%") else \
            "num" if pd.api.types.is_number(next((v for v in df[name] if v is not None), "")) else "text"
        columns.append({"header": name, "format": fmt[kind]})
        width = max(len(name) + 4, min(42, max((len(str(v)) for v in df[name] if v is not None), default=8) + 2))
        ws.set_column(i, i, width, fmt[kind])
    rows = len(df)
    ws.add_table(0, 0, max(rows, 1), len(df.columns) - 1,
                 {"name": table_name, "columns": columns, "data": df.values.tolist(), "style": "Table Style Medium 2"})
    ws.freeze_panes(1, 2)
    return ws, list(df.columns), rows


def _colour(book, ws, headers, rows, column, kind="sign"):
    if column not in headers or rows == 0:
        return
    c = headers.index(column)
    green = book.add_format({"font_color": "#006100", "bg_color": "#C6EFCE"})
    red = book.add_format({"font_color": "#9C0006", "bg_color": "#FFC7CE"})
    ws.conditional_format(1, c, rows, c, {"type": "cell", "criteria": ">", "value": 0, "format": green})
    ws.conditional_format(1, c, rows, c, {"type": "cell", "criteria": "<", "value": 0, "format": red})


def write_portfolio_report(review_df: pd.DataFrame, summary: dict, path: Path | None = None) -> Path:
    path = path or OUTPUT_DIR / "Personal_Portfolio_Report.xlsx"
    path.parent.mkdir(parents=True, exist_ok=True)
    checks = portfolio.reconcile(portfolio.load_holdings(), portfolio.load_broker_totals())
    recon = pd.DataFrame([{"Check": c.name, "Calculated": float(c.calculated), "Broker": float(c.broker),
                           "Difference": float(c.difference), "Allowed": float(c.tolerance), "Status": c.status}
                          for c in checks])
    hold = review_df.reindex(columns=list(HOLDINGS_COLS)).rename(columns=HOLDINGS_COLS)
    tech = review_df.reindex(columns=list(TECH_COLS)).rename(columns=TECH_COLS)

    with pd.ExcelWriter(path, engine="xlsxwriter") as writer:
        book = writer.book
        bold = book.add_format({"bold": True})
        title = book.add_format({"bold": True, "font_size": 14})
        money = book.add_format({"num_format": "₹#,##0.00"})
        pct = book.add_format({"num_format": "0.00"})
        ws = book.add_worksheet("Summary")
        ws.set_column(0, 0, 38)
        ws.set_column(1, 1, 22)
        ws.write(0, 0, "Personal Portfolio Report", title)
        lines = [
            ("Prices as of (exchange close)", ", ".join(summary["price_dates"]), None),
            ("Holdings", summary["holdings"], None),
            ("Holdings with a stored price", summary["priced"], None),
            ("Total invested", summary["invested"], money),
            ("Market value", summary["market_value"], money),
            ("Unrealized P&L", summary["unrealized_pl"], money),
            ("Overall return %", summary["return_pct"], pct),
            ("P&L on the latest trading day", summary["day_pl"], money),
            ("Top 5 holdings weight %", summary["top5_weight_pct"], pct),
            ("Top 10 holdings weight %", summary["top10_weight_pct"], pct),
        ]
        for r, (label, value, f) in enumerate(lines, start=2):
            ws.write(r, 0, label, bold)
            ws.write(r, 1, value, f)
        ws.write(len(lines) + 3, 0, "Research actions are not assessed yet: fundamentals are not loaded.")
        ws.write(len(lines) + 4, 0, "Split/bonus adjustments are derived from exchange previous-close values.")

        hws, hh, hr = _table(book, "Portfolio_Holdings", hold, "tblPortfolioHoldings")
        for col in ("Unrealized_PL", "Unrealized_Return_%", "Daily_Change_%"):
            _colour(book, hws, hh, hr, col)
        tws, th, tr = _table(book, "Technical_Analysis", tech, "tblTechnicalAnalysis")
        for col in ("1W_Change_%", "1M_Change_%", "1Y_Change_%"):
            _colour(book, tws, th, tr, col)
        _table(book, "Reconciliation", recon, "tblReconciliation")

        chart = book.add_chart({"type": "bar"})
        w = hh.index("Portfolio_Weight_%")
        n = hh.index("Company_Name")
        chart.add_series({"name": "Portfolio weight %", "categories": ["Portfolio_Holdings", 1, n, hr, n],
                          "values": ["Portfolio_Holdings", 1, w, hr, w]})
        chart.set_title({"name": "Allocation by holding (%)"})
        chart.set_legend({"none": True})
        chart.set_size({"width": 720, "height": 760})
        ws.insert_chart("D2", chart)
    return path

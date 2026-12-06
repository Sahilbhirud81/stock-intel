"""Streamlit app. Run:  .venv\\Scripts\\streamlit run app\\app.py"""
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from stockintel import portfolio, prices, review, technicals, universe  # noqa: E402

st.set_page_config(page_title="Stock Intelligence", layout="wide")


@st.cache_data(ttl=300)
def load_review():
    df, detail = review.analyse()
    return df, review.summary(df), detail


@st.cache_data(ttl=300)
def load_history(isin: str, nse_symbol) -> pd.DataFrame:
    symbols = [nse_symbol] if isinstance(nse_symbol, str) else None
    one = prices.history_for(prices.load([isin], nse_symbols=symbols), isin, nse_symbol)
    return prices.adjust_for_corporate_actions(one) if len(one) else one


page = st.sidebar.radio("Page", ["My Portfolio", "Buy/Add/Hold/Sell Decisions", "Holding chart",
                                 "Sector Intelligence", "Market Scan", "Rounding Bottom Scanner",
                                 "Reports and Research", "All NSE/BSE stocks", "Reconciliation"])
st.sidebar.caption("Price-based screening only. Fundamentals, overall scores and research actions "
                   "are not loaded yet.")


@st.cache_data(ttl=300)
def load_scan():
    from stockintel import scan
    return scan.latest()


@st.cache_data(ttl=300)
def load_sectors():
    from stockintel import indices, sectors
    s = load_scan()
    b = sectors.breadth(s, indices.load_industry()) if s is not None else None
    return sectors.analyse(indices.load(), b)


def two_decimals(df):
    return {c: st.column_config.NumberColumn(format="%.2f") for c in df.select_dtypes("number").columns}


if page == "Sector Intelligence":
    from stockintel import sectors
    st.title("Sector Intelligence")
    sec = load_sectors()
    st.caption(f"NSE sector index closes to {sec['as_of'].dropna().max()}. Score is out of 45: price momentum (20), "
               "relative strength against Nifty 500 (15) and breadth (10). Earnings growth, long-term growth, "
               "government support and valuation (55 points) are not measured yet.")
    show = sec[["sector_rank", "sector_name", "classification", "ret_1w", "ret_1m", "ret_3m", "ret_6m", "ret_1y",
                "rs_n50_3m", "rs_n500_3m", "breadth_pct", "new_52w_highs", "pe", "momentum_score_of_45",
                "score_parts_available", "sector_index"]]
    show.columns = ["Rank", "Sector", "Classification", "1W %", "1M %", "3M %", "6M %", "1Y %", "RS vs Nifty 50 (3M)",
                    "RS vs Nifty 500 (3M)", "Breadth % above 200 DMA", "New 52W highs", "P/E", "Score / 45",
                    "Score parts available (of 3)", "Index"]
    st.dataframe(show, hide_index=True, width="stretch", height=38 * (len(show) + 1), column_config=two_decimals(show))
    top = sec.dropna(subset=["ret_3m"]).sort_values("ret_3m")
    fig = go.Figure(go.Bar(x=top["ret_3m"], y=top["sector_name"], orientation="h"))
    fig.update_layout(title="3-month return by sector index (%)", height=900, margin=dict(l=10, r=10, t=40, b=10))
    st.plotly_chart(fig, width="stretch")
    st.caption("No official index, not tracked yet: " + ", ".join(sectors.NOT_TRACKED))
    st.stop()

if page in ("Market Scan", "Rounding Bottom Scanner"):
    s = load_scan()
    if s is None:
        st.warning("No scan stored yet. Run: python -m stockintel market-scan")
        st.stop()
    counts = s["screening_status"].value_counts()
    if page == "Market Scan":
        st.title("Market Scan")
        st.caption(f"Level 1 automated price screening as of {s['scan_date'].iloc[0]}. Not company research. "
                   "Technical score is 0-100 from trend (30), relative strength (25), momentum (15), "
                   "distance from 52-week high (15), volume (10) and trend strength (5).")
        cols = st.columns(len(counts) + 1)
        cols[0].metric("Eligible equities", f"{len(s):,}")
        for col, (name, n) in zip(cols[1:], counts.items()):
            col.metric(name, f"{n:,}")
        only = st.multiselect("Screening status", list(counts.index), default=["Screened"])
        text = st.text_input("Search company or symbol")
        minimum = st.slider("Minimum technical score", 0, 100, 0)
        v = s[s["screening_status"].isin(only)]
        if text:
            v = v[v["company_name"].str.contains(text, case=False, regex=False, na=False)
                  | v["nse_symbol"].astype(str).str.contains(text, case=False, regex=False)]
        if minimum:
            v = v[v["technical_score"] >= minimum]
        v = v[["company_name", "nse_symbol", "bse_code", "close", "technical_score", "rs_percentile", "chg_1m_pct",
               "chg_6m_pct", "chg_1y_pct", "rsi_14", "median_turnover_cr", "liquidity_status", "trend",
               "breakout_status", "sme_flag", "screening_status"]].sort_values("technical_score", ascending=False)
        st.write(f"{len(v):,} stocks")
        st.dataframe(v, hide_index=True, width="stretch", column_config=two_decimals(v))
    else:
        st.title("Rounding Bottom Scanner")
        st.caption("Rule-based detection on about 14 months of split-adjusted prices, so bases longer than about "
                   "a year cannot be seen. A detected pattern describes past prices; it is not a forecast. "
                   "Target is the measured move (neckline plus base depth), a scenario and not a prediction.")
        rb = s[s.get("pattern") == "Rounding Bottom"] if "pattern" in s else s.iloc[0:0]
        stages = st.multiselect("Stage", sorted(rb["rb_stage"].unique()), default=sorted(rb["rb_stage"].unique()))
        rb = rb[rb["rb_stage"].isin(stages)]
        v = rb[["company_name", "nse_symbol", "close", "rb_stage", "rb_confidence", "rb_formation_date",
                "rb_duration_days", "rb_neckline", "rb_base_low", "rb_depth_pct", "rb_breakout_date",
                "rb_volume_confirmation", "rb_retest_status", "rb_measured_target", "rb_invalidation_level",
                "rb_risk_reward", "technical_score", "median_turnover_cr"]].sort_values("rb_confidence", ascending=False)
        st.write(f"{len(v)} candidates")
        st.dataframe(v, hide_index=True, width="stretch", column_config=two_decimals(v))
    st.stop()

if page == "Buy/Add/Hold/Sell Decisions":
    df, s, detail = load_review()
    st.title("Buy / Add / Hold / Sell decisions")
    st.caption(f"Rule-based research actions on prices of {', '.join(s['price_dates'])}. Decision support only; "
               "nothing is ever executed. WAIT means the company's financial statements are not loaded, "
               "so no opinion is given.")
    counts = df["recommended_action"].value_counts()
    for col, (name, n) in zip(st.columns(len(counts)), counts.items()):
        col.metric(name, n)
    for r in df.sort_values("weight_pct", ascending=False).to_dict("records"):
        d = detail[r["stock_id"]]["decision"]
        with st.expander(f"{r['company_name']}  |  {d['action']}  |  {r['weight_pct']:.1f}% of portfolio"):
            st.write(" ".join(d["reasons"]))
            a, b = st.columns(2)
            a.markdown("**Positives**\n\n" + ("\n".join(f"- {x}" for x in d["positives"]) or "- None recorded"))
            b.markdown("**Negatives**\n\n" + ("\n".join(f"- {x}" for x in d["negatives"]) or "- None recorded"))
            if d["levels"]:
                st.dataframe(pd.DataFrame([{"Level": k.replace("_", " ").capitalize(),
                                            "Value": (f"{v['value'][0]:,.2f} to {v['value'][1]:,.2f}"
                                                      if isinstance(v["value"], tuple) else
                                                      (f"{v['value']:,.2f}" if v["value"] is not None else "n/a")),
                                            "What it is": v["type"], "Method": v["method"]}
                                           for k, v in d["levels"].items()]), hide_index=True, width="stretch")
            sc = detail[r["stock_id"]]["score"]
            if sc:
                st.write(f"Overall score {sc['overall_score']}/100, fundamental score {sc['fundamental_score']}/100. "
                         f"Not available: {', '.join(sc['unavailable']) or 'nothing'}.")
                st.json(sc["parts"])
    st.stop()

if page == "Reports and Research":
    st.title("Reports and Research")
    root = Path(__file__).resolve().parents[1] / "data"
    files = sorted(list((root / "reports").glob("*.md")) + list((root / "research").glob("*/*.md")),
                   key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        st.info("No reports yet. Run: python -m stockintel daily-report")
        st.stop()
    pick = st.selectbox("Document", files, format_func=lambda p: f"{p.parent.name}/{p.name}")
    st.markdown(pick.read_text(encoding="utf-8"))
    st.stop()

if page == "My Portfolio":
    df, s, _ = load_review()
    st.title("My Portfolio")
    st.caption(f"Prices: exchange close of {', '.join(s['price_dates'])}. Not live prices.")
    a, b, c, d = st.columns(4)
    a.metric("Invested", f"₹{s['invested']:,.0f}")
    b.metric("Market value", f"₹{s['market_value']:,.0f}", f"{s['day_pl']:,.0f} last trading day")
    c.metric("Unrealized P&L", f"₹{s['unrealized_pl']:,.0f}", f"{s['return_pct']:.2f}%")
    d.metric("Top 5 / Top 10 weight", f"{s['top5_weight_pct']:.1f}% / {s['top10_weight_pct']:.1f}%")
    show = df[["company_name", "nse_symbol", "quantity", "average_cost", "close", "chg_1d_pct", "market_value",
               "unrealized_pl", "unrealized_return_pct", "weight_pct", "rsi_14", "trend", "recommended_action"]]
    show.columns = ["Company", "Symbol", "Qty", "Avg cost", "Close", "Day %", "Value", "P&L", "Return %",
                    "Weight %", "RSI 14", "Trend", "Action"]
    st.dataframe(show.sort_values("Weight %", ascending=False), hide_index=True, width="stretch",
                 height=38 * (len(show) + 1),
                 column_config={k: st.column_config.NumberColumn(format="%.2f")
                                for k in ["Avg cost", "Close", "Day %", "Value", "P&L", "Return %", "Weight %", "RSI 14"]})
    fig = go.Figure(go.Bar(x=show.sort_values("Weight %")["Weight %"], y=show.sort_values("Weight %")["Symbol"],
                           orientation="h"))
    fig.update_layout(title="Allocation by holding (%)", height=760, margin=dict(l=10, r=10, t=40, b=10))
    st.plotly_chart(fig, width="stretch")

elif page == "Holding chart":
    df, _, _ = load_review()
    st.title("Holding chart")
    pick = st.selectbox("Holding", df["company_name"].tolist())
    row = df[df["company_name"] == pick].iloc[0]
    h = load_history(row["isin"], row["nse_symbol"])
    if h.empty:
        st.warning("No stored price history for this holding.")
    else:
        fig = go.Figure(go.Candlestick(x=h["date"], open=h["open"], high=h["high"], low=h["low"], close=h["close"],
                                       name="Price"))
        for n in (50, 200):
            fig.add_trace(go.Scatter(x=h["date"], y=technicals.sma(h["close"], n), name=f"{n} DMA"))
        fig.add_hline(y=row["average_cost"], line_dash="dot", annotation_text="Your average cost")
        fig.update_layout(height=600, xaxis_rangeslider_visible=False, margin=dict(l=10, r=10, t=30, b=10))
        st.plotly_chart(fig, width="stretch")
        st.caption(f"{row['price_exchange']} daily closes to {row['price_date']}; "
                   f"{int(row['adjustments_applied'])} split/bonus adjustment(s) derived from exchange data.")
        st.json({k: row[k] for k in ["close", "dma_20", "dma_50", "dma_100", "dma_200", "rsi_14", "macd",
                                     "adx_14", "atr_14", "high_52w", "low_52w", "volume_ratio", "trend"]})

elif page == "All NSE/BSE stocks":
    st.title("All NSE/BSE stocks")
    u = universe.load()
    st.caption(f"{len(u):,} securities by ISIN. Source: NSE equity lists and BSE daily price file; "
               f"last verified {u['last_verified'].iloc[0]}.")
    text = st.text_input("Search by name, symbol, BSE code or ISIN")
    if text:
        mask = u.apply(lambda col: col.astype(str).str.contains(text, case=False, regex=False)).any(axis=1)
        u = u[mask]
    st.dataframe(u, hide_index=True, width="stretch")

else:
    st.title("Reconciliation with broker totals")
    st.caption("Baseline as supplied; LTPs there are historical. Differences are reported, never corrected.")
    checks = portfolio.reconcile(portfolio.load_holdings(), portfolio.load_broker_totals())
    st.dataframe(pd.DataFrame([{"Check": c.name, "Calculated": float(c.calculated), "Broker": float(c.broker),
                                "Difference": float(c.difference), "Allowed": float(c.tolerance),
                                "Status": c.status} for c in checks]), hide_index=True)
    st.subheader("Verified identities")
    st.dataframe(pd.read_csv(universe.IDENTITY_FILE, dtype=str), hide_index=True, width="stretch")

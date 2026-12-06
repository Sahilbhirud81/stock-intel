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
    df = review.build()
    return df, review.summary(df)


@st.cache_data(ttl=300)
def load_history(isin: str, nse_symbol) -> pd.DataFrame:
    symbols = [nse_symbol] if isinstance(nse_symbol, str) else None
    one = prices.history_for(prices.load([isin], nse_symbols=symbols), isin, nse_symbol)
    return prices.adjust_for_corporate_actions(one) if len(one) else one


page = st.sidebar.radio("Page", ["My Portfolio", "Holding chart", "All NSE/BSE stocks", "Reconciliation"])
st.sidebar.caption("Stage 1 build. Fundamentals, scoring and research actions are not loaded yet.")

if page == "My Portfolio":
    df, s = load_review()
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
    df, _ = load_review()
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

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


page = st.sidebar.radio("Page", ["My Portfolio", "AI Portfolio Review", "Ask the AI", "Keep on Eye", "AI Suggestions", "Concalls and News", "Crossovers and Volume",
                                 "Buy/Add/Hold/Sell Decisions", "Holding chart",
                                 "Sector Intelligence", "Market Scan", "Rounding Bottom Scanner", "Chart Patterns",
                                 "Backtesting", "Reports and Research", "All NSE/BSE stocks", "Reconciliation"])
st.sidebar.caption("Exchange closing prices, not live. Research support only: nothing is guaranteed "
                   "and no order is ever placed.")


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

AI_LIMITS = ("AI opinion built from public web pages and the stored prices. It can be wrong or out of date, management "
             "guidance is a statement and not a fact, no call recording was listened to, nothing is guaranteed and no "
             "order is placed. Open the source links before acting.")


def render_answer(a: dict):
    """One AI review (a holding or any other company) in full."""
    f, val, case = a.get("final_view") or {}, a.get("valuation") or {}, a.get("multibagger_case") or {}
    st.markdown(f"### {a.get('company_name')}: {a['action']}")
    st.caption(f"{a['confidence']} confidence · reviewed {a.get('reviewed_on')} · close {a.get('close_at_review')} on "
               f"{a.get('price_date')} · " + ("you own this" if a.get("owned", True) else "you do not own this"))
    if a.get("question"):
        st.markdown(f"**You asked:** {a['question']}")
    st.write(a["summary"])
    st.markdown(f"**Conclusion:** {f.get('conclusion') or a['summary']}")
    for label, key in (("Order book", "order_book"), ("Future growth", "future_growth")):
        url = f.get(f"{key}_source_url")
        st.markdown(f"**{label}:** {f.get(key) or 'Not found'}" + (f" [source]({url})" if url else ""))
    st.markdown(f"**Valuation:** {val.get('view')}. {val.get('detail') or ''} [source]({val['source_url']})" if val
                else "**Valuation:** Not found with a source.")
    if case:
        st.markdown(f"**Multibagger case: {case.get('potential')}.** {case.get('why') or ''}")
        x, y = st.columns(2)
        x.markdown("**What must go right**\n\n" + "\n".join(f"- {i}" for i in case.get("what_must_go_right") or ["Not stated"]))
        y.markdown("**What could break it**\n\n" + "\n".join(f"- {i}" for i in case.get("what_could_break_it") or ["Not stated"]))
        st.caption("A judgement about the business, not a forecast. Most candidates do not become multibaggers.")
    if a.get("thesis"):
        st.write(a["thesis"])
    x, y = st.columns(2)
    x.markdown("**Reasons for**\n\n" + "\n".join(f"- {i}" for i in a["reasons_for"]))
    y.markdown("**Reasons against**\n\n" + "\n".join(f"- {i}" for i in a["reasons_against"]))
    st.markdown("**What would change this view**\n\n" + "\n".join(f"- {i}" for i in a["what_would_change_this_view"]))
    if a.get("latest_results"):
        L = a["latest_results"]
        st.markdown(f"**Latest results ({L.get('period')})**: {L.get('headline')} [source]({L['source_url']})")
    if a.get("concall"):
        C = a["concall"]
        st.markdown(f"**Concall {C.get('quarter') or ''}** ({C.get('source_type') or 'written report'}) "
                    f"[source]({C['source_url']})\n\n" + "\n".join(f"- {i}" for i in C.get("highlights") or [])
                    + (f"\n\nKey takeaway: {C['key_takeaway']}" if C.get("key_takeaway") else ""))
    if a.get("news"):
        st.markdown("**News**\n\n" + "\n".join(
            f"- {n.get('date') or ''}: {n['headline']} ({n.get('impact') or ''}) [source]({n['source_url']})" for n in a["news"]))
    st.markdown("**Could not find or confirm**\n\n" + "\n".join(f"- {i}" for i in a["data_gaps"] or ["Nothing listed"]))


if page == "Ask the AI":
    from stockintel import ai, watch
    st.title("Ask the AI about a company")
    st.caption("Type any NSE or BSE company. The AI gets the stored price facts, researches the business on the web "
               "and answers: for a company you own, buy more / hold / book partial profit / reduce / exit; for one "
               "you do not own, buy / buy on dips / keep on eye / avoid. " + AI_LIMITS)
    query = st.text_input("Company name, NSE symbol or BSE code", placeholder="for example: Tata Power, or HAL")
    question = st.text_input("Your question about it (optional)", placeholder="for example: is the order book growing?")
    saved = watch.load_all()
    if query.strip():
        matches = watch.find_company(query)
        if not len(matches):
            st.warning("No listed company matches that. Try the NSE symbol or part of the name.")
        else:
            label = lambda i: (f"{matches.at[i, 'company_name']} ({watch.key_of(matches.loc[i].to_dict())})"
                               + (f", {matches.at[i, 'industry']}" if isinstance(matches.at[i, 'industry'], str) else ""))
            choice = st.selectbox("Which company", list(matches.index), format_func=label)
            row = matches.loc[choice].to_dict()
            if row.get("screening_status") != "Screened":
                st.info(f"The app did not score this stock on the chart: {row.get('screening_status')}.")
            df, _, _ = load_review()
            mine = df[df["isin"] == row.get("isin")]
            key = mine["supplied_symbol"].iloc[0] if len(mine) else watch.key_of(row)
            earlier = saved.get(key) or (ai.load_all().get(key) if len(mine) else None)
            if st.button("Research this company now (takes a few minutes)", type="primary"):
                with st.spinner("The AI is reading results, the concall, order book and news on the web..."):
                    answer = watch.research_row(row, question.strip() or None)
                if answer["status"] != "ok":
                    st.error(answer["status"])
                else:
                    render_answer(answer)
            elif earlier:
                st.caption(f"Saved answer from {earlier.get('reviewed_on')}. Press the button for a fresh one.")
                render_answer(earlier)
    if saved:
        st.subheader("Earlier answers")
        st.dataframe(pd.DataFrame([{"Company": a.get("company_name"), "Symbol": k, "Answer": a["action"],
                                    "Confidence": a["confidence"], "Asked on": a.get("reviewed_on"),
                                    "Conclusion": (a.get("final_view") or {}).get("conclusion") or a["summary"]}
                                   for k, a in saved.items()]).sort_values("Asked on", ascending=False),
                     hide_index=True, width="stretch", column_config={"Conclusion": st.column_config.TextColumn(width="large")})
    st.stop()

if page == "Keep on Eye":
    import json as _json
    from stockintel import watch
    st.title("Keep on Eye")
    eye = _json.loads(watch.EYE_FILE.read_text(encoding="utf-8")) if watch.EYE_FILE.exists() else None
    st.caption("Stocks you do not own where the chart timing looks good and the AI then researched the business: growth, "
               "valuation, order book, risks and whether there is a multibagger case. These are candidates to research "
               "further, not predictions: most candidates do not become multibaggers. " + AI_LIMITS)
    if not eye:
        st.warning("No list yet. Run: python -m stockintel keep-on-eye")
        st.stop()
    answers = watch.load_all()
    t = watch.keep_on_eye_table(eye, answers)
    st.caption(f"Built {eye['built_on']} from the market scan of {eye['scan_date']}: {eye['shortlisted']} shortlisted, "
               f"{eye['researched']} researched. Refresh: python -m stockintel keep-on-eye")
    with st.expander("How this list is chosen, and what it cannot see"):
        st.write(eye["criteria"])
    if not len(t):
        st.warning("The shortlist was built but no company was researched successfully. Run keep-on-eye again.")
        st.stop()
    good = t[t["verdict"] != "AVOID"]
    a, b, c, d = st.columns(4)
    a.metric("Buy", int((t["verdict"] == "BUY").sum()))
    b.metric("Buy on dips", int((t["verdict"] == "BUY ON DIPS").sum()))
    c.metric("Keep on eye", int((t["verdict"] == "KEEP ON EYE").sum()))
    d.metric("Checked and rejected", int((t["verdict"] == "AVOID").sum()))
    show = t[["rank", "company_name", "industry", "verdict", "confidence", "multibagger_potential", "valuation",
              "timing", "close", "technical_score", "conclusion"]]
    show.columns = ["Rank", "Company", "Industry", "AI verdict", "Confidence", "Multibagger case", "Valuation",
                    "Why the timing looks good", "Close", "Tech score", "Conclusion"]
    st.dataframe(show, hide_index=True, width="stretch", column_config={
        **two_decimals(show), "Conclusion": st.column_config.TextColumn(width="large")})
    st.subheader("Full research on each")
    for r in t.to_dict("records"):
        with st.expander(f"{r['rank']}. {r['company_name']}  |  {r['verdict']}  |  multibagger case "
                         f"{r['multibagger_potential']}  |  valuation {r['valuation']}"):
            st.markdown(f"**Why the timing looks good:** {r['timing']}")
            render_answer(answers[r["symbol"]])
    st.stop()

if page == "AI Portfolio Review":
    from stockintel import ai
    st.title("AI Portfolio Review")
    df, s, _ = load_review()
    reviews = {k: v for k, v in ai.load_all().items() if k in set(df["supplied_symbol"])}
    port = ai.load_portfolio_review()
    st.caption("What the AI would do with each holding, and its conclusion, order book and future growth for each. "
               "Built from public web pages and the stored prices. It is an opinion: it can be wrong or out of date, "
               "management guidance is a statement and not a fact, no call recording was listened to, nothing is "
               "guaranteed and no order is placed. Refresh: python -m stockintel ai-review")
    if not reviews:
        st.warning("No AI review yet. Run: python -m stockintel ai-review")
        st.stop()
    info = df.set_index("supplied_symbol")
    names = info["company_name"].to_dict()
    acts = ai.final_actions(reviews, port or {})
    acts = {k: v for k, v in acts.items() if k in names}
    by_symbol = {h["symbol"]: h for h in (port or {}).get("holdings", [])}
    if port:
        st.subheader("Overall")
        st.write(port["overall"])
        if port.get("concentration"):
            st.write(port["concentration"])
        a, b = st.columns(2)
        a.markdown("**Strengths**\n\n" + "\n".join(f"- {x}" for x in port["strengths"]))
        b.markdown("**Risks**\n\n" + "\n".join(f"- {x}" for x in port["risks"]))
        a, b = st.columns(2)
        a.markdown("**Add to these first, if you have new money**\n\n"
                   + ("\n".join(f"{i}. {names.get(x, x)}" for i, x in enumerate(port["add_first"], 1)) or "None named"))
        b.markdown("**Cut these first, if you need cash or want less risk**\n\n"
                   + ("\n".join(f"{i}. {names.get(x, x)}" for i, x in enumerate(port["trim_first"], 1)) or "None named"))
        st.caption(f"Portfolio review dated {port['reviewed_on']}, from {port['holdings_reviewed']} of "
                   f"{port['holdings_total']} holdings' reviews.")
    else:
        st.info("No whole-portfolio review yet, so holdings are grouped by each stock's own AI action. "
                "Run: python -m stockintel portfolio-ai-review")
    st.subheader("What to do with each holding")
    counts = [(name, syms) for name, syms in ai.grouped(acts) if syms]
    for col, (name, syms) in zip(st.columns(len(counts)), counts):
        col.metric(name.split(" (")[0], len(syms))
    for name, syms in counts:
        st.markdown(f"**{name}: {len(syms)}**")
        tbl = pd.DataFrame([{
            "Holding": names[k], "Sector": info.at[k, "sector"], "Weight %": info.at[k, "weight_pct"],
            "Conviction rank": by_symbol.get(k, {}).get("conviction_rank"),
            "Why": by_symbol.get(k, {}).get("reason") or reviews[k]["summary"],
            "Stock's own AI view": reviews[k]["action"] if k in reviews else None,
            "Chart-rule action": info.at[k, "recommended_action"]} for k in syms])
        tbl = tbl.sort_values(["Conviction rank", "Weight %"], ascending=[True, False], na_position="last")
        st.dataframe(tbl, hide_index=True, width="stretch", column_config={
            "Weight %": st.column_config.NumberColumn(format="%.2f"), "Why": st.column_config.TextColumn(width="large")})
    if port and port.get("watch_next"):
        st.markdown("**Watch next**\n\n" + "\n".join(f"- {x}" for x in port["watch_next"]))
    st.subheader("Conclusion, order book and future growth")
    pick = st.selectbox("Holding", ["All holdings"] + sorted(reviews, key=lambda k: names.get(k, k)),
                        format_func=lambda k: names.get(k, k))
    old = []
    for k in (sorted(reviews, key=lambda k: -info.at[k, "weight_pct"]) if pick == "All holdings" else [pick]):
        v, f = reviews[k], reviews[k].get("final_view")
        if not f:
            old.append(names[k])
            continue
        with st.container(border=True):
            st.markdown(f"#### {names[k]}  —  {acts.get(k, v['action'])}")
            st.caption(f"{info.at[k, 'sector']} · {info.at[k, 'weight_pct']:.1f}% of portfolio · stock review "
                       f"{v['reviewed_on']} ({v['confidence']} confidence)")
            st.markdown(f"**Conclusion:** {f.get('conclusion') or v['summary']}")
            for label, key in (("Order book", "order_book"), ("Future growth", "future_growth")):
                url = f.get(f"{key}_source_url")
                as_of = f" (as of {f['order_book_as_of']})" if key == "order_book" and f.get("order_book_as_of") and url else ""
                st.markdown(f"**{label}{as_of}:** {f.get(key) or 'Not found'}" + (f" [source]({url})" if url else ""))
    if old:
        st.info("Reviewed before conclusion, order book and future growth were added; run ai-review again for: "
                + ", ".join(old))
    st.stop()

if page == "AI Suggestions":
    from stockintel import ai
    st.title("AI Suggestions")
    df, s, _ = load_review()
    reviews = ai.load_all()
    st.caption("AI analyst opinion for each holding, from the stored price facts plus web research on results, concall "
               "reports and news (each kept item has a source link). It can be wrong or out of date, no call recording "
               "was listened to, nothing is guaranteed and no order is placed. Refresh: python -m stockintel ai-review")
    if not reviews:
        st.warning("No AI review yet. Run: python -m stockintel ai-review")
        st.stop()
    for r in df.sort_values("weight_pct", ascending=False).to_dict("records"):
        v = reviews.get(r["supplied_symbol"])
        if not v:
            continue
        with st.expander(f"{r['company_name']}  |  AI: {v['action']} ({v['confidence']})  |  chart rules: "
                         f"{r['recommended_action']}  |  {r['weight_pct']:.1f}%"):
            st.write(v["summary"])
            st.write(v["thesis"])
            a, b = st.columns(2)
            a.markdown("**Reasons for**\n\n" + "\n".join(f"- {x}" for x in v["reasons_for"]))
            b.markdown("**Reasons against**\n\n" + "\n".join(f"- {x}" for x in v["reasons_against"]))
            st.markdown("**What would change this view**\n\n" + "\n".join(f"- {x}" for x in v["what_would_change_this_view"]))
            if v.get("latest_results"):
                L = v["latest_results"]
                st.markdown(f"**Latest results ({L.get('period')})**: {L.get('headline')} [source]({L['source_url']})")
            if v.get("concall"):
                C = v["concall"]
                st.markdown(f"**Concall {C.get('quarter') or ''}** [source]({C['source_url']})\n\n"
                            + "\n".join(f"- {x}" for x in C.get("highlights") or [])
                            + (f"\n\nGuidance: {C['guidance']}" if C.get("guidance") else ""))
            if v.get("news"):
                st.markdown("**News**\n\n" + "\n".join(
                    f"- {n.get('date') or ''}: {n['headline']} ({n.get('impact') or ''}) [source]({n['source_url']})"
                    for n in v["news"]))
            st.markdown("**Could not find or confirm**\n\n" + "\n".join(f"- {x}" for x in v["data_gaps"]))
    st.stop()

if page == "Concalls and News":
    from stockintel import ai
    st.title("Concalls and News")
    df, _, _ = load_review()
    reviews = {k: v for k, v in ai.load_all().items() if k in set(df["supplied_symbol"])}
    st.caption("Found by the AI review through web search; each item has its source link and items without one were "
               "dropped. Concall summaries come from written reports of the call: no recording was listened to and "
               "the full transcript may not have been read. Not an official exchange feed, so it can miss things. "
               "Refresh: python -m stockintel ai-review")
    if not reviews:
        st.warning("No AI review yet. Run: python -m stockintel ai-review")
        st.stop()
    names = df.set_index("supplied_symbol")["company_name"].to_dict()
    pick = st.selectbox("Holding", ["All holdings"] + sorted(reviews, key=lambda k: names.get(k, k)),
                        format_func=lambda k: names.get(k, k))
    chosen = reviews if pick == "All holdings" else {pick: reviews[pick]}
    st.subheader("Concall summaries")
    missing = [names.get(k, k) for k, v in chosen.items() if not v.get("concall")]
    for k, v in chosen.items():
        C = v.get("concall")
        if not C:
            continue
        with st.expander(f"{names.get(k, k)}  |  {C.get('quarter') or 'quarter not stated'}  |  {C.get('date') or ''}",
                         expanded=pick != "All holdings"):
            if C.get("key_takeaway"):
                st.markdown(f"**Key takeaway:** {C['key_takeaway']}")
            st.markdown("\n".join(f"- {x}" for x in C.get("highlights") or []))
            for label, key in (("Guidance", "guidance"), ("Growth guidance", "growth_guidance"),
                               ("Margin guidance", "margin_guidance"), ("Capex and expansion", "capex_expansion"),
                               ("Order book", "order_book"), ("Risks mentioned", "risks_mentioned"), ("Key risk", "key_risk")):
                if C.get(key):
                    st.markdown(f"**{label}:** {C[key]}")
            st.markdown(f"Source: {C.get('source_type') or 'written report of the call'}. [Open the source]({C['source_url']})")
    if missing:
        st.info("No concall summary with a source was found for: " + ", ".join(missing))
    st.caption("To analyse a transcript yourself: download the PDF from the company's investor page and run "
               "python -m stockintel concall-review SYMBOL transcript.pdf. The website concalls.in does the same kind "
               "of extraction (growth and margin guidance, capex, order book, key risk, key takeaway) from a PDF you "
               "upload there; it is a tool, not a library of calls, so there is nothing on it for this app to read.")
    st.subheader("Latest results")
    res = pd.DataFrame([{"Holding": names.get(k, k), "Period": v["latest_results"].get("period"),
                         "Headline": v["latest_results"].get("headline"),
                         "Revenue growth": v["latest_results"].get("revenue_growth_yoy"),
                         "Profit growth": v["latest_results"].get("profit_growth_yoy"),
                         "Source": v["latest_results"].get("source_url")}
                        for k, v in chosen.items() if v.get("latest_results")])
    st.dataframe(res, hide_index=True, width="stretch", column_config={"Source": st.column_config.LinkColumn(display_text="open")})
    st.subheader("News and announcements")
    news = ai.news_table(chosen)
    if len(news):
        news["Holding"] = news["symbol"].map(names)
        news = news.sort_values("date", ascending=False, na_position="last")[
            ["date", "Holding", "type", "headline", "impact", "source_name", "source_url"]]
        news.columns = ["Date", "Holding", "Type", "Headline", "Impact (AI reading)", "Source", "Link"]
        st.dataframe(news, hide_index=True, width="stretch", height=600,
                     column_config={"Link": st.column_config.LinkColumn(display_text="open")})
    st.stop()

if page == "Crossovers and Volume":
    st.title("Crossovers and Volume")
    st.caption("Golden cross: the 50-day average moved above the 200-day average, a sign the longer trend has turned "
               "up. Death cross: the reverse. Buying surge: a rising day on at least twice the usual volume. These "
               "describe what has already happened; crossovers come late and sometimes reverse. Market lists cover "
               "liquid stocks only and are screening, not company research.")
    df, _, _ = load_review()
    st.subheader("Your holdings")
    mine = df.sort_values("weight_pct", ascending=False)[
        ["supplied_symbol", "sector", "close", "dma_50", "dma_200", "ma_cross", "volume_signal", "rsi_14", "trend",
         "recommended_action"]]
    mine.columns = ["Symbol", "Sector", "Close", "50 DMA", "200 DMA", "50 / 200-day average", "Volume", "RSI",
                    "Trend", "Chart-rule action"]
    st.dataframe(mine, hide_index=True, width="stretch", height=38 * (len(mine) + 1), column_config=two_decimals(mine))
    s = load_scan()
    if s is None or "recent_golden_cross" not in s:
        st.warning("Run: python -m stockintel market-scan")
        st.stop()
    sc = s[s["screening_status"] == "Screened"]
    lists = {"Golden cross in the last 30 trading days": sc[sc["recent_golden_cross"] == True],                # noqa: E712
             "Close to a golden cross (50-day within 2% below the 200-day and rising)": sc[sc["approaching_golden_cross"] == True],  # noqa: E712
             "Buying surge in the last 5 days": sc[sc["volume_signal"].astype(str).str.startswith("Buying surge")],
             "Death cross in the last 30 trading days": sc[sc["recent_death_cross"] == True]}                  # noqa: E712
    pick = st.radio("Whole market", list(lists), horizontal=False)
    v = lists[pick].sort_values("technical_score", ascending=False)[
        ["company_name", "nse_symbol", "close", "ma_cross", "golden_cross_date", "ma_gap_pct", "volume_signal",
         "technical_score", "chg_1m_pct", "median_turnover_cr"]]
    v.columns = ["Company", "NSE", "Close", "50 / 200-day average", "Golden cross on", "50 vs 200 DMA %", "Volume",
                 "Tech score", "1M %", "Turnover Rs cr"]
    st.write(f"{len(v):,} stocks")
    st.dataframe(v, hide_index=True, width="stretch", column_config=two_decimals(v))
    st.stop()

if page == "Chart Patterns":
    st.title("Chart Patterns")
    s = load_scan()
    if s is None or "pattern_status" not in s:
        st.warning("No pattern scan stored yet. Run: python -m stockintel market-scan")
        st.stop()
    st.caption(f"Rule-based shape detection on split-adjusted prices as of {s['scan_date'].iloc[0]}, liquid stocks only. "
               "A pattern describes past prices; patterns fail often and are not forecasts. Level is the breakout "
               "level, target is the measured move (a scenario), invalidation is where the pattern is void.")
    p = s[s["pattern_status"].notna() & s["pattern"].notna() & (s["screening_status"] == "Screened")].copy()
    kinds = sorted(p["pattern"].unique())
    pick = st.multiselect("Pattern", kinds, default=kinds)
    status = st.multiselect("Status", sorted(p["pattern_status"].unique()), default=sorted(p["pattern_status"].unique()))
    p = p[p["pattern"].isin(pick) & p["pattern_status"].isin(status)]
    v = p[["company_name", "nse_symbol", "close", "pattern", "pattern_status", "pattern_level", "pattern_confidence",
           "other_patterns", "technical_score", "trend", "median_turnover_cr"]] \
        .sort_values(["pattern_confidence", "technical_score"], ascending=False)
    st.write(f"{len(v):,} stocks")
    st.dataframe(v, hide_index=True, width="stretch", column_config=two_decimals(v))
    st.stop()

if page == "Backtesting":
    st.title("Backtesting")
    folder = Path(__file__).resolve().parents[1] / "data" / "backtests"
    if not (folder / "summary.csv").exists():
        st.warning("No backtest stored yet. Run: python -m stockintel backtest")
        st.stop()
    import json
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    summary = pd.read_csv(folder / "summary.csv")
    st.caption(f"Past signals on stored prices from {meta['history_from']} to {meta['history_to']} "
               f"({meta['trading_days']} trading days, {meta['symbols_tested']:,} NSE symbols including ones that later "
               f"stopped trading). Entry at the next day's open, {meta['round_trip_cost_pct']}% cost per round trip, "
               f"benchmark {meta['benchmark']}. The period is short and covers one market phase, so this is weak "
               "evidence and says nothing certain about future returns. Results over 2, 3 and 5 years do not exist. "
               "Strategies that need financial statements are not tested.")
    plain = {"BRK": "Breakout to a 60-day high on heavy volume", "TRD": "Price crossing above its 50-day average in an uptrend",
             "RB": "Rounding-bottom breakout"}
    names = summary.drop_duplicates("strategy_id").set_index("strategy_id")["strategy_name"]
    st.markdown("**The three signals tested**\n\n" + "\n".join(f"- **{plain.get(c, c)}**: {n}" for c, n in names.items())
                + "\n\nEach row below answers: if you had bought every time this signal appeared and held for the "
                  "stated period, what happened on average? Win % is the share of trades that made money after "
                  "costs; Excess % is the average return above the Nifty 50 over the same dates.")
    show = summary.drop(columns=["strategy_name"])
    show.insert(0, "signal", show.pop("strategy_id").map(lambda c: plain.get(c, c)))
    st.dataframe(show, hide_index=True, width="stretch", column_config=two_decimals(show))
    trades = pd.read_parquet(folder / "trades.parquet")
    a, b = st.columns(2)
    code = a.selectbox("Signal", list(names.index), format_func=lambda c: plain.get(c, c))
    horizon = b.selectbox("Holding period", [h for h in ("1M", "3M", "6M", "1Y") if h in set(trades["horizon"])])
    t = trades[(trades["strategy_id"] == code) & (trades["horizon"] == horizon)]
    if len(t):
        fig = go.Figure(go.Histogram(x=t["net_return_pct"].clip(-60, 150), nbinsx=60))
        fig.update_layout(title=f"Net return per trade, % ({len(t):,} trades; clipped to -60..150)", height=350,
                          margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig, width="stretch")
        v = t.sort_values("signal_date", ascending=False).drop(columns=["strategy_id", "strategy_name", "isin"]).head(2000)
        st.dataframe(v, hide_index=True, width="stretch", column_config=two_decimals(v))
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
        st.caption("Rule-based detection on the stored split-adjusted prices; bases longer than the stored history "
                   "cannot be seen. A detected pattern describes past prices; it is not a forecast. "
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
               "nothing is ever executed. Where financial statements are not loaded the action is based on the "
               "chart alone (trend, 50/200-day averages, crossovers, volume) and has not checked the business.")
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
    from stockintel import ai
    reviews = ai.load_all()
    df = df.copy()
    df["ai_view"] = df["supplied_symbol"].map(lambda x: reviews[x]["action"] if x in reviews else "Not reviewed yet")
    st.caption("Two opinions per holding. \"Chart-rule action\" comes from fixed rules on trend, the 50 and 200-day "
               "averages, crossovers and volume; it has not checked the business. \"AI view\" comes from the AI "
               "review, which also read results, concall reports and news on the web (see the AI Suggestions page "
               "for its reasons). Research support only; nothing is guaranteed and no order is placed.")
    show = df[["company_name", "nse_symbol", "sector", "quantity", "average_cost", "close", "chg_1d_pct",
               "market_value", "unrealized_pl", "unrealized_return_pct", "weight_pct", "trend", "ma_cross",
               "volume_signal", "recommended_action", "ai_view"]]
    show.columns = ["Company", "Symbol", "Sector", "Qty", "Avg cost", "Close", "Day %", "Value", "P&L", "Return %",
                    "Weight %", "Trend", "50 / 200-day average", "Volume", "Chart-rule action", "AI view"]
    st.dataframe(show.sort_values("Weight %", ascending=False), hide_index=True, width="stretch",
                 height=38 * (len(show) + 1),
                 column_config={k: st.column_config.NumberColumn(format="%.2f")
                                for k in ["Avg cost", "Close", "Day %", "Value", "P&L", "Return %", "Weight %"]})
    left, right = st.columns(2)
    by_sector = df.groupby("sector")["weight_pct"].sum().sort_values()
    fig = go.Figure(go.Bar(x=by_sector.values, y=by_sector.index, orientation="h"))
    fig.update_layout(title="Allocation by sector (%)", height=520, margin=dict(l=10, r=10, t=40, b=10))
    left.plotly_chart(fig, width="stretch")
    fig = go.Figure(go.Bar(x=show.sort_values("Weight %")["Weight %"], y=show.sort_values("Weight %")["Symbol"],
                           orientation="h"))
    fig.update_layout(title="Allocation by holding (%)", height=760, margin=dict(l=10, r=10, t=40, b=10))
    right.plotly_chart(fig, width="stretch")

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

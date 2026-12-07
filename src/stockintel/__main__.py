"""Command entry point: python -m stockintel <command>"""
import argparse
import datetime as dt


def cmd_reconcile(args):
    from . import portfolio
    print(portfolio.report())


def cmd_universe_update(args):
    from . import portfolio, prices, sources, universe
    bse = prices.latest()
    bse = bse[bse["exchange"] == "BSE"]
    if bse.empty:
        raise SystemExit("No prices stored yet. Run prices-update first.")
    as_of = bse["date"].iloc[0]
    u = universe.build(sources.nse_equity_list(), sources.nse_sme_list(), bse, as_of=as_of)
    universe.save(u)
    print(f"Universe saved: {len(u)} ISINs "
          f"(NSE only {sum(u.exchange == 'NSE')}, BSE only {sum(u.exchange == 'BSE')}, both {sum(u.exchange == 'BOTH')}); "
          f"BSE membership as of {as_of}")
    ident = universe.resolve([h.supplied_symbol for h in portfolio.load_holdings()], u)
    ident.to_csv(universe.IDENTITY_FILE, index=False)
    print(f"Holdings resolved: {sum(ident.status == 'RESOLVED')} of {len(ident)}")
    print(ident[["supplied_symbol", "status", "method", "isin", "company_name", "nse_symbol", "bse_code"]]
          .to_string(index=False))


def cmd_prices_update(args):
    from . import prices
    s = prices.update(days_back=args.days,
                      progress=lambda d, n, b: print(f"  saved {d}: NSE {n}, BSE {b}", flush=True))
    print(f"Saved {len(s['saved'])} days, {s['already_present']} already present, "
          f"{len(s['no_data'])} days with no file (weekends, holidays or not yet published), {len(s['errors'])} errors")
    for e in s["errors"]:
        print("  ERROR", e)


def cmd_indices_update(args):
    from . import indices
    s = indices.update()
    print(f"Index closes: saved {s['saved']} days, {s['already_present']} already present, "
          f"{len(s['no_data'])} days without a file, {len(s['errors'])} errors")
    for e in s["errors"] + [f"no file: {d}" for d in s["no_data"]]:
        print("  ", e)
    ind = indices.update_industry()
    print(f"Industry classification saved for {len(ind)} companies ({ind['industry'].nunique()} industries)")


def cmd_market_scan(args):
    import pandas as pd
    from . import scan
    df, s = scan.run(progress=lambda n, total: print(f"  scanned {n} of {total}", flush=True))
    path = scan.save(df, s)
    print(f"Scan date {s['scan_date']}: eligible {s['eligible']}, screened {s['screened']}, "
          f"illiquid {s['illiquid']}, insufficient history {s['insufficient_history']}, "
          f"no price {s['no_price']}, rounding bottoms {s['rounding_bottoms']}, {s['duration_s']}s")
    print("Saved:", path)
    print("This is automated price screening only; no company research and no fundamentals.")
    top = df[df.screening_status == "Screened"].sort_values("technical_score", ascending=False).head(args.top)
    with pd.option_context("display.width", 250, "display.float_format", "{:,.2f}".format):
        print(top[["company_name", "nse_symbol", "close", "technical_score", "rs_percentile", "chg_6m_pct",
                   "median_turnover_cr", "trend", "breakout_status"]].to_string(index=False))
        if "pattern" in df:
            rb = df[df["pattern"] == "Rounding Bottom"].sort_values("rb_confidence", ascending=False).head(args.top)
            print("\nRounding bottoms (rule-based, by confidence):")
            print(rb[["company_name", "nse_symbol", "close", "rb_stage", "rb_neckline", "rb_base_low",
                      "rb_duration_days", "rb_confidence", "technical_score"]].to_string(index=False))


def cmd_sector_scan(args):
    import pandas as pd
    from . import indices, scan, sectors
    latest = scan.latest()
    b = sectors.breadth(latest, indices.load_industry()) if latest is not None else None
    df = sectors.analyse(indices.load(), b)
    cols = ["sector_rank", "sector_name", "classification", "ret_1m", "ret_3m", "ret_6m", "ret_1y",
            "rs_n500_3m", "breadth_pct", "pe", "momentum_score_of_45"]
    with pd.option_context("display.width", 250, "display.float_format", "{:,.2f}".format):
        print(df[[c for c in cols if c in df]].to_string(index=False))
    print("\nScore is out of 45: only price momentum, relative strength and breadth are measured.")
    print("Not tracked (no official index):", ", ".join(sectors.NOT_TRACKED))


def cmd_fundamentals_import(args):
    from . import fundamentals, universe
    fundamentals.INBOX.mkdir(parents=True, exist_ok=True)
    results = fundamentals.import_inbox(universe.load())
    if not results:
        print(f"No .xlsx files in {fundamentals.INBOX}")
        print("Download each company's 'Export to Excel' file from screener.in and put it there,")
        print("named with the NSE symbol, for example GLAND.xlsx.")
    for r in results:
        print(" ", r)


def _review():
    from . import review
    df, _ = review.analyse()
    changed = review.log_actions(df)
    if changed:
        print(f"Action log: {changed} new or changed research action(s) recorded.")
    return df, review.summary(df)


def cmd_portfolio_review(args):
    import pandas as pd
    df, s = _review()
    cols = ["supplied_symbol", "quantity", "average_cost", "close", "price_date", "market_value",
            "unrealized_pl", "unrealized_return_pct", "weight_pct", "rsi_14", "trend",
            "fundamental_score", "technical_score", "recommended_action"]
    with pd.option_context("display.width", 250, "display.float_format", "{:,.2f}".format):
        print(df[cols].to_string(index=False))
    print(f"\nPrices: exchange close of {', '.join(s['price_dates'])}  |  priced {s['priced']} of {s['holdings']}")
    print(f"Invested {s['invested']:,.2f}  |  Value {s['market_value']:,.2f}  |  "
          f"P&L {s['unrealized_pl']:,.2f} ({s['return_pct']:.2f}%)  |  Last day P&L {s['day_pl']:,.2f}")
    print(f"Top 5 weight {s['top5_weight_pct']:.1f}%  |  Top 10 weight {s['top10_weight_pct']:.1f}%")
    waiting = int((df["recommended_action"] == "WAIT").sum())
    if waiting:
        print(f"{waiting} holding(s) show WAIT because their financial statements are not loaded "
              "(see fundamentals-import).")


def cmd_excel_update(args):
    from . import workbook
    out = workbook.update()
    print("Workbook:", out["workbook"])
    if out["backup"]:
        print("Previous version backed up to:", out["backup"])
    print("Focused exports:", ", ".join(p.name for p in out["exports"]))
    empty = [k for k, v in out["rows"].items() if v == 0]
    print(f"Sheets with data: {len(out['rows']) - len(empty)}; empty (no data source yet): {', '.join(empty)}")


def cmd_deep_dive(args):
    from . import research
    print("Written:", research.deep_dive(args.symbol, use_ai=not args.no_ai))


def cmd_document_review(args):
    from pathlib import Path
    from . import research
    print("Written:", research.document_review(args.symbol, Path(args.file), args.kind))


def cmd_daily_report(args):
    from . import report
    if args.pre:
        print("Written:", report.pre_market())
        return
    for s in report.run_pipeline(sync=not args.no_sync, ai_reviews=not args.no_ai):
        print(f"  [{s['status']:>6}] {s['step']}: {s['detail']}")


def cmd_action_history(args):
    import pandas as pd
    from . import review
    if not review.ACTION_LOG.exists():
        print("No research actions recorded yet.")
        return
    log = pd.read_csv(review.ACTION_LOG, dtype=str).fillna("")
    with pd.option_context("display.width", 250, "display.max_colwidth", 70):
        print(log[["date", "company_name", "previous_action", "action_type", "user_executed",
                   "actual_execution_price", "outcome", "reason"]].to_string(index=False))


def cmd_portfolio_risk(args):
    import pandas as pd
    from . import config, prices, review
    df, _ = review.analyse()
    cfg = config.load()
    with pd.option_context("display.width", 200, "display.float_format", "{:,.2f}".format):
        print("Largest positions:")
        print(df.sort_values("weight_pct", ascending=False).head(10)[["supplied_symbol", "market_value", "weight_pct", "trend"]].to_string(index=False))
        by = df.assign(industry=df["industry"].fillna("Not classified")).groupby("industry")["weight_pct"].sum().sort_values(ascending=False)
        print("\nBy industry (% of portfolio):")
        print(by.to_string())
    hist = prices.load(df["isin"].tolist(), nse_symbols=df["nse_symbol"].dropna().tolist())
    series = {}
    for r in df.to_dict("records"):
        one = prices.adjust_for_corporate_actions(prices.history_for(hist, r["isin"], r["nse_symbol"]))
        series[r["supplied_symbol"]] = one.set_index("date")["close"] * r["quantity"]
    value = pd.DataFrame(series).ffill().dropna().sum(axis=1)
    returns = value.pct_change().dropna()
    drawdown = (value / value.cummax() - 1).min() * 100
    print(f"\nCurrent holdings held constant over {len(value)} trading days (not your actual history):")
    print(f"  annualised volatility {returns.std() * (252 ** 0.5) * 100:.1f}%, worst drawdown {drawdown:.1f}%")
    corr = pd.DataFrame(series).ffill().pct_change().corr()
    import numpy as np
    upper = np.triu(np.ones(corr.shape, dtype=bool), k=1)          # each pair once, no self-pairs
    pairs = corr.where(upper).stack().sort_values(ascending=False).head(5)
    print("  most correlated pairs: " + "; ".join(f"{a}/{b} {v:.2f}" for (a, b), v in pairs.items()))
    limit = cfg["maximum_stock_allocation_pct"]
    print(f"\nMaximum allocation per stock: {limit if limit is not None else 'not set (edit the Configuration sheet)'}")
    print("Available capital and risk tolerance: " + ("set" if cfg["available_capital"] is not None else "not set; position sizing is not calculated"))


def cmd_trade(args):
    from . import portfolio, universe
    symbol = args.symbol.upper()
    if args.side.upper() == "BUY":
        known = {h.supplied_symbol for h in portfolio.current_holdings()}
        if symbol not in known:
            hit = universe.resolve([symbol], universe.load()).iloc[0]
            if hit["status"] != "RESOLVED":
                raise SystemExit(f"{symbol} is not an exact NSE or BSE symbol in the universe. Nothing recorded.")
            print(f"New holding: {hit['company_name']} ({hit['isin']})")
    try:
        row = portfolio.record_transaction(symbol, args.side, args.quantity, args.price, args.date, args.note or "")
    except ValueError as exc:
        raise SystemExit(f"Not recorded: {exc}")
    print("Recorded:", {k: v for k, v in row.items() if v != ""})
    pos = portfolio.positions().get(symbol)
    qty = sum(lot["quantity"] for lot in pos["lots"])
    print(f"{symbol} now: {qty} shares in {len(pos['lots'])} lot(s); realised P&L so far {pos['realized_pl']:.2f}")


def cmd_backtest(args):
    import pandas as pd
    from . import backtest
    print("Backtesting every NSE equity in the stored price files. This takes a few minutes.")
    trades, summary, meta = backtest.run(with_patterns=not args.fast,
                                         progress=lambda n, total: print(f"  {n}/{total}", flush=True))
    backtest.save(trades, summary, meta)
    print(f"\nHistory: {meta['history_from']} to {meta['history_to']} ({meta['trading_days']} trading days). "
          f"Benchmark: {meta['benchmark']}. Cost: {meta['round_trip_cost_pct']}% per round trip.")
    if summary.empty:
        print("No completed trades: the stored history is too short.")
        return
    with pd.option_context("display.width", 250, "display.float_format", "{:,.2f}".format):
        print(summary[["strategy_id", "horizon", "trades", "win_rate_pct", "avg_net_return_pct", "median_net_return_pct",
                       "avg_benchmark_return_pct", "avg_excess_return_pct", "share_beating_benchmark_pct",
                       "avg_max_drawdown_pct", "worst_trade_pct"]].to_string(index=False))
    for code, name in backtest.STRATEGIES.items():
        print(f"  {code}: {name}")
    print("Past signals over a short period. This says nothing certain about future returns.")


def cmd_notify(args):
    from . import notify
    ch = notify.channels()
    if not ch:
        print("No notification channel is configured. Copy .env.example to .env and fill it in.")
        return
    subject, text = notify.daily_message()
    if args.dry_run:
        print(f"Would send on: {', '.join(ch)}\n\n{subject}\n\n{text}")
        return
    print(notify.send(subject, text))


def cmd_ai_review(args):
    from . import ai

    def show(r):
        line = f"{r['action']} ({r['confidence']} confidence): {r['summary'][:140]}" if r["status"] == "ok" else r["status"]
        print(f"  {r['symbol']:<11} {line}", flush=True)

    print("AI review with web research. A few minutes per stock; several run at once.")
    results = ai.review_holdings(args.symbols or None, workers=args.workers,
                                 max_age_days=args.older_than, progress=show)
    ok = sum(r["status"] == "ok" for r in results)
    print(f"{ok} of {len(results)} reviewed. AI opinion from public web pages: it can be wrong or out of date, "
          "nothing is guaranteed, and no order is placed. Run 'dashboard' and 'excel-update' to see it.")
    if ok and not args.no_portfolio:
        _portfolio_review(ai)


def _portfolio_review(ai):
    print("Whole-portfolio review...")
    p = ai.review_portfolio()
    if p["status"] != "ok":
        print(" ", p["status"])
        return
    print(" ", p["overall"])
    acts = {h["symbol"]: h["final_action"] for h in p["holdings"]}
    for name, symbols in ai.grouped(acts):
        if symbols:
            print(f"  {name}: {', '.join(symbols)}")


def cmd_portfolio_ai_review(args):
    from . import ai
    _portfolio_review(ai)


def _print_answer(r):
    if r["status"] != "ok":
        print(r["status"])
        return
    f, val, case = r.get("final_view") or {}, r.get("valuation") or {}, r.get("multibagger_case") or {}
    print(f"{r['company_name']} ({r['symbol']}): {r['action']} ({r['confidence']} confidence)"
          f"{' - you own this' if r.get('owned') else ''}")
    print(" ", r["summary"])
    for label, text in (("Conclusion", f.get("conclusion")), ("Order book", f.get("order_book")),
                        ("Future growth", f.get("future_growth")),
                        ("Valuation", f"{val.get('view')}: {val.get('detail')}" if val else None),
                        ("Multibagger case", f"{case.get('potential')}: {case.get('why')}" if case else None)):
        if text:
            print(f"  {label}: {text}")
    print("  AI opinion from public web pages: it can be wrong or out of date, nothing is guaranteed, no order is placed.")


def cmd_ask(args):
    from . import watch
    print("Researching on the web. This takes a few minutes.")
    _print_answer(watch.ask(" ".join(args.company), args.question))


def cmd_keep_on_eye(args):
    from . import watch

    def show(r):
        line = f"{r['action']} ({r['confidence']})" if r["status"] == "ok" else r["status"]
        print(f"  {r['symbol']:<12} {line}", flush=True)

    print("Keep on Eye: timing shortlist from the market scan, then AI research on each. Several minutes.")
    out = watch.build_keep_on_eye(args.count, args.workers, show)
    print(f"{out['researched']} of {out['shortlisted']} shortlisted companies researched.")
    t = watch.keep_on_eye_table()
    for r in t.to_dict("records"):
        print(f"  {r['rank']:>2}. {r['company_name']}: {r['verdict']} | multibagger case {r['multibagger_potential']} "
              f"| valuation {r['valuation']} | {r['timing']}")
    print("Candidates to research further, not predictions. Most candidates do not become multibaggers.")


def cmd_dashboard(args):
    from . import dashboard
    path = dashboard.build()
    print("Written:", path)
    if args.open:
        import webbrowser
        webbrowser.open(path.as_uri())


def cmd_sync(args):
    from . import sync
    print(sync.sync(args.message))


def main() -> None:
    parser = argparse.ArgumentParser(prog="stockintel")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("reconcile", help="Reconcile baseline holdings against broker totals").set_defaults(fn=cmd_reconcile)
    sub.add_parser("universe-update", help="Rebuild the NSE/BSE universe and resolve holdings").set_defaults(fn=cmd_universe_update)
    p = sub.add_parser("prices-update", help="Download missing daily price files")
    p.add_argument("--days", type=int, default=420, help="How many calendar days back to check")
    p.set_defaults(fn=cmd_prices_update)
    sub.add_parser("indices-update", help="Download NSE index closes and industry classification").set_defaults(fn=cmd_indices_update)
    p = sub.add_parser("market-scan", help="Level 1 technical scan of all eligible NSE/BSE equities")
    p.add_argument("--top", type=int, default=15)
    p.set_defaults(fn=cmd_market_scan)
    sub.add_parser("sector-scan", help="Sector momentum from NSE sector indices").set_defaults(fn=cmd_sector_scan)
    sub.add_parser("fundamentals-import", help="Import screener.in export files from inbox/screener").set_defaults(fn=cmd_fundamentals_import)
    sub.add_parser("portfolio-review", help="Holdings with latest stored prices and technicals").set_defaults(fn=cmd_portfolio_review)
    sub.add_parser("excel-update", help="Regenerate the portfolio Excel report").set_defaults(fn=cmd_excel_update)
    p = sub.add_parser("stock-deep-dive", help="Research note on one holding (AI narrative via Claude Code)")
    p.add_argument("symbol")
    p.add_argument("--no-ai", action="store_true", help="Facts only, skip the AI narrative")
    p.set_defaults(fn=cmd_deep_dive)
    for name, kind in (("concall-review", "concall"), ("quarterly-review", "quarterly"), ("orderbook-review", "orderbook")):
        p = sub.add_parser(name, help=f"AI review of a {kind} document you supply (PDF or text)")
        p.add_argument("symbol")
        p.add_argument("file", help="Path to the transcript, results or presentation file")
        p.set_defaults(fn=cmd_document_review, kind=kind)
    p = sub.add_parser("daily-report", help="Full post-market run: data, scan, workbook, report, sync")
    p.add_argument("--pre", action="store_true", help="Write the pre-market note only")
    p.add_argument("--no-sync", action="store_true")
    p.add_argument("--no-ai", action="store_true", help="Skip refreshing AI reviews (they refresh weekly)")
    p.set_defaults(fn=cmd_daily_report)
    sub.add_parser("portfolio-action-history", help="Past research actions and what you did").set_defaults(fn=cmd_action_history)
    sub.add_parser("portfolio-risk", help="Concentration, volatility, drawdown, correlation").set_defaults(fn=cmd_portfolio_risk)
    p = sub.add_parser("trade", help="Record a trade you have already made: trade buy GLAND 2 3400 --date 2026-12-08")
    p.add_argument("side", choices=["buy", "sell", "split", "bonus"])
    p.add_argument("symbol")
    p.add_argument("quantity", help="Shares; for split, new shares per old; for bonus, bonus shares per share held")
    p.add_argument("price", nargs="?", help="Price per share (buy and sell only)")
    p.add_argument("--date", help="YYYY-MM-DD, default today")
    p.add_argument("--note")
    p.set_defaults(fn=cmd_trade)
    p = sub.add_parser("backtest", help="Test the price-based signals on stored history")
    p.add_argument("--fast", action="store_true", help="Skip the slower rounding-bottom strategy")
    p.set_defaults(fn=cmd_backtest)
    p = sub.add_parser("notify", help="Send the daily summary to Telegram/email (if configured in .env)")
    p.add_argument("--dry-run", action="store_true", help="Show the message without sending it")
    p.set_defaults(fn=cmd_notify)
    p = sub.add_parser("ai-review", help="AI analyst view of each holding with web research (results, concall, news)")
    p.add_argument("symbols", nargs="*", help="Holdings to review; default all")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--older-than", type=int, help="Only holdings whose last AI review is older than this many days")
    p.add_argument("--no-portfolio", action="store_true", help="Skip the whole-portfolio review that follows")
    p.set_defaults(fn=cmd_ai_review)
    p = sub.add_parser("portfolio-ai-review", help="AI review of the whole portfolio: buy, hold, partial sell, reduce, exit")
    p.set_defaults(fn=cmd_portfolio_ai_review)
    p = sub.add_parser("ask", help="Ask the AI about any listed company: information and buy / avoid / sell / keep on eye")
    p.add_argument("company", nargs="+", help="NSE symbol, BSE code or company name")
    p.add_argument("--question", help="Your own question about the company")
    p.set_defaults(fn=cmd_ask)
    p = sub.add_parser("keep-on-eye", help="Best-timed stocks from the scan, researched by the AI for growth and valuation")
    p.add_argument("--count", type=int, default=12)
    p.add_argument("--workers", type=int, default=4)
    p.set_defaults(fn=cmd_keep_on_eye)
    p = sub.add_parser("dashboard", help="Rebuild the HTML dashboard page (dashboard/dashboard.html)")
    p.add_argument("--open", action="store_true", help="Open it in the browser")
    p.set_defaults(fn=cmd_dashboard)
    p = sub.add_parser("sync", help="Two-way sync with GitHub (pull then push)")
    p.add_argument("-m", "--message", default="Sync")
    p.set_defaults(fn=cmd_sync)
    args = parser.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()

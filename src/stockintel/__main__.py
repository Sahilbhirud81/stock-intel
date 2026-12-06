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


def _review():
    from . import review
    df = review.build()
    return df, review.summary(df)


def cmd_portfolio_review(args):
    import pandas as pd
    df, s = _review()
    cols = ["supplied_symbol", "quantity", "average_cost", "close", "price_date", "market_value",
            "unrealized_pl", "unrealized_return_pct", "weight_pct", "rsi_14", "trend"]
    with pd.option_context("display.width", 250, "display.float_format", "{:,.2f}".format):
        print(df[cols].to_string(index=False))
    print(f"\nPrices: exchange close of {', '.join(s['price_dates'])}  |  priced {s['priced']} of {s['holdings']}")
    print(f"Invested {s['invested']:,.2f}  |  Value {s['market_value']:,.2f}  |  "
          f"P&L {s['unrealized_pl']:,.2f} ({s['return_pct']:.2f}%)  |  Last day P&L {s['day_pl']:,.2f}")
    print(f"Top 5 weight {s['top5_weight_pct']:.1f}%  |  Top 10 weight {s['top10_weight_pct']:.1f}%")
    print("Research actions: not yet assessed (fundamentals not loaded).")


def cmd_excel_update(args):
    from . import excel
    df, s = _review()
    print("Written:", excel.write_portfolio_report(df, s))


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
    sub.add_parser("portfolio-review", help="Holdings with latest stored prices and technicals").set_defaults(fn=cmd_portfolio_review)
    sub.add_parser("excel-update", help="Regenerate the portfolio Excel report").set_defaults(fn=cmd_excel_update)
    p = sub.add_parser("sync", help="Two-way sync with GitHub (pull then push)")
    p.add_argument("-m", "--message", default="Sync")
    p.set_defaults(fn=cmd_sync)
    args = parser.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()

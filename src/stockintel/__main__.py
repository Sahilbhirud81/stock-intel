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
    sub.add_parser("portfolio-review", help="Holdings with latest stored prices and technicals").set_defaults(fn=cmd_portfolio_review)
    sub.add_parser("excel-update", help="Regenerate the portfolio Excel report").set_defaults(fn=cmd_excel_update)
    p = sub.add_parser("sync", help="Two-way sync with GitHub (pull then push)")
    p.add_argument("-m", "--message", default="Sync")
    p.set_defaults(fn=cmd_sync)
    args = parser.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()

# Stock Intelligence

Personal Indian stock market research and portfolio tool. Research and decision support only:
it never places orders and never guarantees returns.

## Status

Built and tested: portfolio import and review, trade recording (FIFO lots), NSE/BSE universe, daily
prices, technicals, market-wide technical scan, nine chart patterns, sector momentum, financial
engine and 100-point score, rule-based research actions, AI research notes and document reviews
through Claude Code, order-book and concall tables from documents you supply, price-signal
backtesting, the 32-sheet workbook, the daily pipeline, Telegram/email notifications and two-way sync.

Every holding gets two opinions: a chart-rule action (price, 50/200-day averages, crossovers,
volume) and an AI analyst view built with web research (`ai-review`). Importing screener.in exports
(see `docs/USER_GUIDE.md`) adds a check of the financial statements to the chart-rule action.

Docker (optional): `docker compose up app` serves the app on http://localhost:8501; tested.

Written but not tested: real Telegram/email delivery (no credentials were available; only the
failure and "not configured" paths are tested).

Not built: automatic download of announcements, results and transcripts; the news table;
whole-market financial statements (no free legitimate source); backtests of strategies that need
financial statements. See `progress/progress.html`, `docs/USER_GUIDE.md` and `docs/CALCULATIONS.md`.

## Set up on a machine (Windows)

```powershell
git clone https://github.com/Sahilbhirud81/stock-intel.git
cd stock-intel
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
```

## Commands

Run as `.venv\Scripts\python -m stockintel <command>` with `PYTHONPATH=src`.

| Command | What it does |
|---|---|
| `reconcile` | Checks the baseline holdings against the broker totals |
| `prices-update` | Downloads missing daily NSE and BSE price files |
| `universe-update` | Rebuilds the NSE/BSE universe and re-verifies the holdings' identities |
| `indices-update` | Downloads NSE index closes and the industry classification |
| `market-scan` | Level 1 technical scan of every eligible NSE/BSE equity, with rounding-bottom detection |
| `sector-scan` | Sector momentum ranking from NSE sector indices |
| `portfolio-review` | Holdings with latest stored close, P&L, weights and technicals |
| `fundamentals-import` | Imports screener.in export files from `inbox/screener` |
| `portfolio-risk` | Concentration, volatility, drawdown and correlation |
| `portfolio-action-history` | Past research actions and what you did about them |
| `stock-deep-dive SYMBOL` | Research note on a holding, with AI narrative through Claude Code |
| `concall-review`, `quarterly-review`, `orderbook-review SYMBOL FILE` | AI review of a document you supply |
| `excel-update` | Rebuilds the 32-sheet workbook and the six focused exports in `output/` |
| `daily-report` | Full run: data, scan, workbook, post-market report, sync (`--pre` for the pre-market note) |
| `trade buy/sell/split/bonus SYMBOL QTY [PRICE]` | Records a trade you have already made. The baseline file is never changed |
| `backtest` | Tests the price-based signals on the stored history (`--fast` skips the rounding bottom) |
| `notify` | Sends the daily summary to Telegram/email if configured in `.env` (`--dry-run` to preview) |
| `sync` | Two-way sync with GitHub: commit, pull, push. Refuses while the repo is public |

| `ai-review [SYMBOLS]` | AI analyst view of each holding with web research: action, reasons, results, concall, news with source links |
| `portfolio-ai-review` | AI review of the whole portfolio: which holdings to buy more, hold, partly sell, reduce or exit, ranked (runs after `ai-review` automatically) |
| `ask COMPANY [--question "..."]` | Ask the AI about any NSE/BSE company: information, conclusion, order book, future growth, valuation and buy / buy on dips / keep on eye / avoid (or hold / reduce / exit if you own it) |
| `keep-on-eye` | Timing shortlist from the market scan, each researched by the AI for growth, valuation and a multibagger case. Candidates, not predictions |
| `dashboard` | Rebuilds the HTML dashboard page `dashboard/dashboard.html` (`--open` to open it) |

Start everything: double-click `Run Application.bat` (rebuilds the HTML dashboard, starts the app and
opens both; on a new machine the first run also installs the Python packages). Stop the app:
double-click `Stop Application.bat`.

App only: `.venv\Scripts\streamlit run app\app.py`

Tests: `.venv\Scripts\python -m pytest`

## Data

| Path | Content | Source |
|---|---|---|
| `data/portfolio/baseline_*.{csv,json}` | Holdings and broker totals as supplied. Never overwritten | User |
| `data/portfolio/holdings_identity.csv` | Verified company name, ISIN, NSE symbol, BSE code | NSE and BSE files |
| `data/universe/universe.csv` | One row per ISIN | NSE equity lists, BSE daily price file |
| `data/prices/YYYY/YYYY-MM-DD.parquet` | Daily prices, both exchanges. Add-only | NSE and BSE bhavcopy |

| `data/indices/YYYY/YYYY-MM-DD.parquet` | Daily closes, P/E and P/B of all NSE indices. Add-only | NSE index close file |
| `data/universe/industry.csv` | Industry of about 750 companies | NSE Nifty Total Market list |
| `data/scans/YYYY-MM-DD.parquet`, `scan_history.csv` | Market scan results and run log | Calculated |

Daily routine: `prices-update`, `indices-update`, `market-scan`, `excel-update`, `sync`.

## Known limits

- Prices are end-of-day closes, not live.
- The exchange price files are not split-adjusted. Splits and large bonus issues are inferred from
  the overnight price gap and ISIN change; small bonus issues and demergers are not detected.
  A stock with a jump too large to be ordinary trading that could not be explained is marked
  "Price data needs checking" and is not scored.
- Fundamental and overall scores and BUY/HOLD/EXIT research exist only for companies whose
  statements you have imported.
- No market capitalisation (the free files carry no share counts).
- Sector score is out of 45, not 100: only momentum, relative strength and breadth are measured.
- Stored price history starts in February 2025, so patterns longer than that are invisible and
  the backtest covers less than two years and one market phase.
- Chart patterns are rule-based shape detection. They describe the past and fail often.
- BSE membership means "appeared in the BSE daily price file on the last update date".
- Stocks with median daily turnover under Rs 1 crore are marked Illiquid and not scored.

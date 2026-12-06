# Stock Intelligence

Personal Indian stock market research and portfolio tool. Research and decision support only:
it never places orders and never guarantees returns.

## Status

Built: portfolio import and review, NSE/BSE universe, daily prices, technicals, market-wide
technical scan, rounding-bottom detection, sector momentum, financial engine and 100-point score,
rule-based research actions, AI research notes through Claude Code, the 32-sheet workbook, the
daily pipeline and two-way sync.

Needs the user's input: financial statements arrive as screener.in exports the user downloads
(see `docs/USER_GUIDE.md`); until then every holding shows WAIT.

Not built: automatic announcements, results and transcript download; order-book and news tables;
other chart patterns; backtesting; Telegram and email alerts; Docker packaging; recording trades.
See `progress/progress.html`, `docs/USER_GUIDE.md` and `docs/CALCULATIONS.md`.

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
| `sync` | Two-way sync with GitHub: commit, pull, push. Refuses while the repo is public |

App: `.venv\Scripts\streamlit run app\app.py`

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
- No fundamentals yet, so there is no fundamental or overall score and no BUY/HOLD/EXIT research.
- No market capitalisation (the free files carry no share counts).
- Sector score is out of 45, not 100: only momentum, relative strength and breadth are measured.
- Rounding-bottom detection sees about 14 months of history; longer bases are invisible to it.
- BSE membership means "appeared in the BSE daily price file on the last update date".
- Stocks with median daily turnover under Rs 1 crore are marked Illiquid and not scored.

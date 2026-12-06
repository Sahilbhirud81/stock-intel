# Stock Intelligence

Personal Indian stock market research and portfolio tool. Research and decision support only:
it never places orders and never guarantees returns.

## Status

Stage 1 (foundation and portfolio) is built. Fundamentals, scoring, sector analysis, research
actions, the 32-sheet workbook and automation are not built yet. See `progress/progress.html`.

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
| `portfolio-review` | Holdings with latest stored close, P&L, weights and technicals |
| `excel-update` | Regenerates `output/Personal_Portfolio_Report.xlsx` |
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

Known limits: prices are end-of-day closes, not live. Split and bonus adjustments are derived from
the exchanges' adjusted previous-close values, not from an official corporate-action feed. BSE
membership means "appeared in the BSE daily price file on the last update date".

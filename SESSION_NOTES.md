# SESSION_NOTES: handover for the next AI model

Written 2026-12-07 at the end of session 3. Read this file first; it replaces the conversation history.
The owner's list of required sections was cut off when pasted, so the sections below are the writer's choice.

## 1. What this project is

A personal Indian stock market research and portfolio tool for one user with 31 holdings.
It gives research support only. It never places orders and never guarantees returns.

- Project folder: `H:\stock-intel` (Windows 11, PowerShell 5.1).
- Private GitHub repo: https://github.com/Sahilbhirud81/stock-intel (branch `main`).
- Must run on two Windows machines. All data is stored as files in the repo and synced both ways through Git.
- No Claude API key. AI features call the Claude Code CLI (`claude -p`) using the user's existing login.
- The user is not a programmer. Write to them in plain language, say where to click, and keep replies short.
  They often repeat a request when they cannot find a feature in the app, so say exactly which page it is on.

## 2. Rules from the user that stay in force (verbatim)

- "Never guarantee multibagger returns or treat AI-generated predictions as established facts."
- "Never overwrite the original baseline data."
- "Report discrepancies instead of silently modifying the portfolio."
- "Never execute or submit a broker order."
- "Never mark a transaction as executed until I confirm it."
- "Do not rely on fragile website scraping as the primary source."
- "Never bypass authentication, CAPTCHAs, paywalls or provider restrictions."
- "Never fabricate financial statements, prices, news, order books or conference-call statements."
- "Use environment variables for all credentials."
- "Never hardcode API keys or passwords."
- "Never access my broker account using stored passwords."
- "Missing or stale data must never receive a positive score."
- "Do not invent my available cash or risk tolerance."
- "Never substitute simulated data for actual market information without clearly labelling it."
- "Never claim to have listened to a recording when the recording or transcript was inaccessible."
- "Do not claim a feature is complete until it has actually been implemented and tested."
- "Preserve existing project files and create backups before modifying anything important."
- "Do not claim that Claude CLI itself remains active in the background after I close the terminal."

Other standing limits:

- A probe of the NSE/BSE website APIs was blocked by Claude Code's safety classifier ("Unauthorized Access").
  Do not work around it. Only the public daily archive files (bhavcopy, index closes, equity lists) are used.
- screener.in downloads are not automated (login needed). The user must export files by hand.
- The user's email address is private. Commits use `Sahilbhirud81@users.noreply.github.com`.
- Telegram/SMTP secrets go in `.env` (git-ignored), never in chat or code.
- The spec fixes the workbook at 32 sheets in a set order with set columns. Do not add sheets or columns.
- `Watchlist` and `Configuration` sheets and the action-log execution columns are typed in by the user and read
  back on the next `excel-update`. Never write generated rows or a note row into `Watchlist` (it broke read-back).

## 3. How to run things

Python 3.13 venv at `H:\stock-intel\.venv`. Always set `PYTHONPATH=src`.

```powershell
Set-Location H:\stock-intel; $env:PYTHONPATH='src'
.\.venv\Scripts\python.exe -m stockintel <command>
.\.venv\Scripts\python.exe -m pytest -q          # 128 tests, about 30 seconds
```

- Start: double-click `Run Application.bat` (rebuilds the HTML page, starts Streamlit on port 8501, opens both;
  creates `.venv` and installs `requirements.txt` if missing). Stop: `Stop Application.bat`.
- Git is not on PATH: `%LOCALAPPDATA%\Programs\Git\cmd\git.exe`. Use `python -m stockintel sync`
  (commit, pull, push; refuses if the repo is public). Commit messages from `sync` are just "Sync".
- Docker (optional): `docker compose up app`. Tested in session 2, not re-tested since.

Tool quirks seen in Claude Code on this machine:

- The shell working directory resets on every call; start each command with `Set-Location H:\stock-intel`.
- Python progress bars on stderr break piped output. Run scripts with
  `Start-Process ... -NoNewWindow -Wait -RedirectStandardOutput x.out -RedirectStandardError x.err`, then read the files.
- `Start-Process -ArgumentList` splits on spaces; wrap an argument with spaces in embedded double quotes.
- `.bat` files must have CRLF line endings (`.gitattributes` enforces it).
- App page check: `streamlit.testing.v1.AppTest.from_file(<absolute path to app\app.py>)`, select each sidebar
  page, assert no exception. Headless Edge (`msedge --headless=new --dump-dom file:///...`) checks the HTML page.

## 4. Commands (`python -m stockintel ...`)

`reconcile`, `universe-update`, `prices-update`, `indices-update`, `market-scan`, `sector-scan`,
`fundamentals-import`, `portfolio-review`, `portfolio-risk`, `portfolio-action-history`, `excel-update`,
`stock-deep-dive SYMBOL`, `concall-review|quarterly-review|orderbook-review SYMBOL FILE`,
`daily-report [--pre] [--no-ai] [--no-sync]`, `trade buy|sell|split|bonus SYMBOL QTY [PRICE]`,
`backtest [--fast]`, `notify [--dry-run]`, `dashboard [--open]`, `sync`, and the AI commands:

| Command | What it does |
|---|---|
| `ai-review [SYMBOLS] [--workers N] [--older-than DAYS] [--no-portfolio]` | Web-research review of each holding, then the whole-portfolio review |
| `portfolio-ai-review` | Only the whole-portfolio pass (no web access; uses stored reviews) |
| `ask COMPANY [--question "..."]` | Review of any NSE/BSE company |
| `keep-on-eye [--count 12] [--workers 4]` | Timing shortlist from the scan, then AI research on each |

## 5. Code map (`src/stockintel/`)

| File | Role |
|---|---|
| `portfolio.py`, `transactions.py` | Baseline holdings (never changed), trades with FIFO lots |
| `sources.py`, `prices.py`, `indices.py`, `universe.py` | Exchange archive downloads, one Parquet per trading day, split/bonus inference, `adj_suspect` flag |
| `technicals.py`, `signals.py`, `patterns.py`, `scan.py` | Indicators, golden/death cross and volume signals, 9 chart patterns, market scan |
| `sectors.py` | Sector momentum score out of 45 |
| `fundamentals.py`, `decisions.py` | screener.in importer, 100-point score, rule engine; `price_only` chart-rule action when no financials |
| `review.py` | Holdings table used everywhere: `review.analyse()` returns `(holdings, detail)` |
| `research.py` | `claude -p` runner, deep dives, document reviews, order-book/concall tables from user PDFs |
| `ai.py` | Per-holding AI review with web search; final view; valuation; multibagger case; whole-portfolio review |
| `watch.py` | `find_company`, `ask`, timing `shortlist`, `build_keep_on_eye`, `keep_on_eye_table` |
| `backtest.py` | Three price signals, 21/63/126/250-day horizons, 0.4% cost, Nifty 50 benchmark |
| `workbook.py` | 32-sheet workbook + 6 exports, read-back of user entries, backups in `output/backups` |
| `dashboard.py` | Self-contained `dashboard/dashboard.html` (embedded JSON, `<` escaped as `\u003c`, vanilla JS) |
| `report.py`, `notify.py`, `sync.py`, `config.py`, `__main__.py` | Daily pipeline, Telegram/email, Git sync, settings, CLI |

App: `app/app.py` (Streamlit, 17 sidebar pages). Scripts: `scripts/start_app.ps1`, `stop_app.ps1`,
`register_tasks.ps1`. Docs: `README.md`, `docs/USER_GUIDE.md`, `docs/CALCULATIONS.md`,
`progress/progress.html` (reads `progress/progress-data.js`; update it when status changes).

### AI design that must be kept

- `ai.run_claude_web(prompt, timeout, tools)` runs `claude -p --tools <tools> --allowedTools <tools>` in an empty
  temp folder. Web research uses `WebSearch,WebFetch`; the portfolio pass uses `tools=""`.
- Share counts and cost are never sent to the AI; only weight and return percentages.
- One prompt (`ai.PROMPT`) serves both cases through `ai.research(facts, base, owned, question)`.
  Owned actions: `ai.ACTIONS`. Not owned: `ai.CANDIDATE_ACTIONS` (BUY, BUY ON DIPS, KEEP ON EYE, AVOID).
- `ai.validate` drops any result, concall, news item, order book, future growth or valuation that has no
  `http(s)` source link and records the drop in `data_gaps`. "Not applicable: ..." / "Not found" need no link.
  Multibagger potential is forced to High / Medium / Low / Not enough evidence.
- A malformed answer is requested once more (`ai.ATTEMPTS = 2`). A failed review is never saved over a good one.
- `ai.validate_portfolio` keeps only real holdings and allowed actions; a holding it misses keeps its own action.
- A user question is passed inside `<question>` tags as data, cut to 500 characters.
- `watch.build_keep_on_eye` reuses answers under `watch.REUSE_DAYS` (3) old so a rerun only fills gaps.

## 6. Data layout (all in Git unless noted)

| Path | Content |
|---|---|
| `data/portfolio/baseline_*` | Holdings and broker totals as supplied. Never overwrite |
| `data/portfolio/holdings_identity.csv`, `holdings_sector.csv` | Verified identity; sector and business assigned by hand |
| `data/prices/YYYY/*.parquet`, `data/indices/YYYY/*.parquet` | 449 trading days, 2025-02-10 to 2026-12-04. Add-only |
| `data/universe/`, `data/scans/`, `data/backtests/` | Universe (5,794 ISINs), scan results, backtest trades and summary |
| `data/research/ai_reviews/<SYMBOL>.json` | Per-holding AI review (31 files) |
| `data/research/ai_portfolio_review.json` | Whole-portfolio review |
| `data/research/ask/<SYMBOL>.json` | Answers from Ask the AI and Keep on Eye research |
| `data/research/keep_on_eye.json` | The current Keep on Eye shortlist |
| `data/research/tables/{orderbook,concall}.csv` | Rows extracted from PDFs the user supplies (empty so far) |
| `output/` (git-ignored) | Workbook and exports; rebuilt on each machine |
| `inbox/` (git-ignored) | Where the user drops screener.in exports (`inbox/screener/`) |

## 7. Current state (2026-12-07)

Built and tested (128 tests pass, 17 app pages load, workbook has 32 sheets, last commit `0676f8f` plus this file):

- Portfolio import and reconciliation, trades, universe, prices, technicals, market scan (5,053 eligible, 1,390 scored),
  chart patterns, sector ranking, backtest (about 11,900 trades), workbook, HTML dashboard, daily pipeline, sync.
- Chart-rule action for every holding (no blanket WAIT) and an AI view for all 31 holdings, re-run on
  2026-12-06/07 with conclusion, order book and future growth. 29 of 31 have a sourced concall summary.
- Whole-portfolio review: 9 accumulate on dips, 12 hold, 6 hold with caution, 3 book partial profit
  (GLAND, KMEW, PARAS), 1 reduce (AVANTEL). Add first: SJS, MAHABANK, GRWRHITECH, RADICO, CPPLUS.
  Trim first: AVANTEL, ANANTRAJ, PARAS, KMEW, GLAND.
- Ask the AI: tested for real once (Tata Power, not owned). The owned-company path through `ask` is covered only
  by the shared code and unit tests, not by a real run.
- Keep on Eye: 12 companies researched (9 buy on dips, 2 keep on eye, 1 avoid; none rated High multibagger potential).
- `Run Application.bat` first-run setup tested on a copy without `.venv`. In that test the app was already
  running from `H:`, so starting the app from the copy was not exercised.

Known gaps and limits (be honest about these with the user):

1. No financial statements are loaded. `inbox/screener/` is empty and the importer has only been tested on a
   made-up file. Sheets `Financial_Annual`, `Financial_Quarterly`, `Quarterly_Results_Review`,
   `OPM_EPS_Profit_Growth`, `Fundamental_Analysis` are empty; `Watchlist` is empty until the user types in it.
2. The 31 holding reviews were made before `valuation` and `multibagger_case` were added to the prompt, so those
   two fields are missing for holdings (present for Ask and Keep on Eye). They fill in at the next `ai-review`.
3. Keep on Eye checks valuation only for the timing shortlist; there are no whole-market fundamentals
   (no free legitimate source).
4. AI reviews read public web pages, often third-party summaries or transcript sites, not always the official
   filing. No recording is ever listened to. Each concall records its `source_type`.
5. A full `ai-review` of 31 holdings takes about 45 minutes and can hit the user's Claude 5-hour usage limit
   (it did once; failed items were re-run). The daily pipeline only refreshes reviews older than 7 days.
6. Telegram/email have never been sent for real (no `.env`). Scheduled tasks are written but not registered.
7. Pull on the second machine has never been tried. A zip copy works if `.venv` is left out.
8. `concall-review` on a real transcript PDF has never been run (only a made-up document).
9. concalls.in is an upload-a-PDF extraction tool with a payment step, not a library of calls. Nothing can be
   read from it. Its field layout was built into the AI review. The user asked several times to "refer" to it;
   this has been explained and is noted in the app and the user guide.
10. Streamlit Cloud deployment was advised against: the portfolio is private, AI needs the local Claude login,
    there is no persistence, and the repo is about 230 MB.

## 8. Waiting on the user

- screener.in exports into `H:\stock-intel\inbox\screener\` (start with one file to prove the importer).
- `.env` from `.env.example` for Telegram/email.
- Running `scripts\register_tasks.ps1` once for the daily schedule.
- Cloning on the second machine and running `Run Application.bat`, then `sync`.

## 9. Sensible next steps

1. Re-run `ai-review` when usage allows, so holdings get `valuation` and `multibagger_case`; then show both
   on the AI Portfolio Review page (the renderer `render_answer` in `app/app.py` already handles them).
2. When the first screener.in file arrives, run `fundamentals-import`, fix whatever the real format breaks,
   and check the 100-point score and the financial sheets.
3. Run `concall-review` on one real transcript with the user and compare with the web-research summary.
4. Test `sync` pull on the second machine.
5. Possible improvements the user has hinted at: a more decisive agent, more Keep on Eye candidates
   (raise `--count`), and a Keep on Eye refresh inside the daily pipeline (not wired in yet; cost is the concern).

## 10. Working method that has held up

- Change code, add or update tests, run pytest, run the app page check, rebuild Excel and the HTML page,
  restart the app, update `progress/progress-data.js` and the docs, then `sync`.
- Before any long AI run, test the prompt on one symbol.
- When reporting, lead with where the user can see the thing, then the limits. Never call something done
  that was not run.

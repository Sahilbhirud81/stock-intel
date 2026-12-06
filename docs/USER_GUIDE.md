# User guide

All commands: `.venv\Scripts\python -m stockintel <command>` from the project folder, with
`$env:PYTHONPATH = "src"` set first. The app: `.venv\Scripts\streamlit run app\app.py`.

## Daily use

One command does everything: `daily-report`. It downloads new prices and index closes, refreshes
the universe, scans the market, rebuilds the Excel workbook and exports, writes the post-market
report and syncs with GitHub. `daily-report --pre` writes the short pre-market note.

To run it automatically, run `scripts\register_tasks.ps1` once, on one machine only. The tasks
run only while that PC is on.

## Two ways to look at the results

- HTML dashboard: `dashboard\dashboard.html`. One file, opens by double-click, needs nothing running,
  and travels through Git to the other machine. Tabs: portfolio, decisions, sectors, market scan,
  chart patterns, backtest. Click a column heading to sort; type in the box to filter. It is rebuilt by
  `daily-report` and by `dashboard`, so it is as fresh as the last run.
- Interactive app (price charts, more filters): `scripts\start_app.ps1` starts it and opens
  http://localhost:8501. It runs only while its window is open.

## Two opinions on every holding

1. Chart-rule action. Fixed rules on price, the 50 and 200-day averages, golden and death crosses and
   volume. Always available. It has not looked at the business unless financial statements are loaded.
2. AI analyst view. `ai-review` gives the AI the stored price facts and lets it search the web for the
   latest results, concall reports, order wins and news. It returns BUY MORE, ACCUMULATE ON DIPS, HOLD,
   HOLD WITH CAUTION, BOOK PARTIAL PROFIT, REDUCE, EXIT or WAIT with reasons for and against, what would
   change the view, and a source link for each item. Items without a link are dropped.

`ai-review` reviews all holdings (about 40 minutes); `ai-review GLAND KMEW` reviews just those.
`daily-report` refreshes reviews older than 7 days (`--no-ai` skips that). It uses Claude Code's login
on this PC, so it counts against your Claude usage.

The AI view is an opinion built from public web pages. It can be wrong or out of date, it has not
listened to any call, and it does not know your cash, goals or tax position. When the two opinions
disagree, read the reasons before doing anything. Nothing is guaranteed and no order is placed.

## Crossovers and volume

The "Crossovers & Volume" tab of the dashboard lists, for your holdings and the whole market: golden
crosses (50-day average moving above the 200-day) in the last 30 trading days, stocks close to one,
death crosses, and buying surges (a rising day on at least twice normal volume).

## Sector of each holding

`data\portfolio\holdings_sector.csv` holds the sector and line of business of each holding, assigned
from the company's main business (it is not an exchange classification). Edit it if you disagree, and
add a row when you buy a new stock.

## Loading financial statements (improves both opinions)

The chart-rule action checks the business only once statements are loaded. To load them:

1. Log in to screener.in, open the company page, click "Export to Excel".
2. Save the file into `inbox\screener\`, named with the NSE symbol, for example `GLAND.xlsx`.
3. Run `fundamentals-import`, then `portfolio-review`.

Re-export after each quarterly result. Stored periods are never overwritten; changed figures are
logged in `data\fundamentals\restatements.csv`.

## AI research notes (no API key)

These use Claude Code's own login on this PC.

- `stock-deep-dive GLAND`: note on one holding from the app's stored facts.
- `concall-review GLAND path\to\transcript.pdf`: review of a concall transcript you downloaded.
- `quarterly-review GLAND path\to\results.pdf`: review of a results document.
- `orderbook-review GLAND path\to\presentation.pdf`: order-book review of a presentation.

Notes are saved under `data\research\<SYMBOL>\`. The AI is given only the facts or the document
you supply; verify figures against the original.

## Changing holdings

After you have made a trade with your broker, record it:

- `trade buy GLAND 2 3400 --date 2026-12-08`
- `trade sell KMEW 10 1250`
- `trade split KMEW 5` (each share became 5) or `trade bonus KMEW 1` (1 bonus share per share held)

Trades go to `data\portfolio\transactions.csv`. Sales use the oldest shares first (FIFO) and the
realised profit is kept. `data\portfolio\baseline_holdings.csv` is the original record and is
never changed, so do not edit it by hand. The app never places an order: a research action in a
report stays a suggestion until you record what you actually did.

## Order-book and concall tables

`orderbook-review` and `concall-review` also store rows for the Order_Book_Analysis and
Concall_Analysis sheets (`data\research\tables\`). Only confirmed orders count as order book. An
order-book number that cannot be found in the document's text is removed rather than kept.
Running the same document again replaces its rows. Verify the figures against the original.

## Backtesting

`backtest` tests three price-based signals on the stored history and writes
`data\backtests\`. See the Backtesting page of the app. Read the limits printed with the result:
the period is short, so treat it as weak evidence.

## Notifications (optional)

Copy `.env.example` to `.env`, fill in Telegram and/or email settings, then `notify --dry-run` to
preview and `notify` to send. `daily-report` sends the summary automatically once configured.
`.env` never goes to GitHub, so set it up on each machine.

## Docker (optional)

Start Docker Desktop, then:

- `docker compose up -d app` serves the app on http://localhost:8501 (`docker compose down` stops it).
- `docker compose run --rm job portfolio-review` runs any command inside the container.

Data stays in the project folder. AI research notes and `sync` use Claude Code and Git on Windows
itself, so run those two outside Docker. Docker is not needed: the virtual environment does everything.

## Setting up Telegram alerts (about 3 minutes)

1. In Telegram, open a chat with `@BotFather`, send `/newbot`, follow the prompts. It gives you a token.
2. Open a chat with your new bot and send it any message.
3. In a browser open `https://api.telegram.org/bot<TOKEN>/getUpdates` and note the number after `"chat":{"id":`.
4. Copy `.env.example` to `.env`, put the token in `TELEGRAM_BOT_TOKEN` and the number in `TELEGRAM_CHAT_ID`.
5. Run `notify --dry-run`, then `notify`.

Keep the token private: anyone holding it can send messages as your bot.

## Excel

`output\Indian_Stock_Market_Intelligence.xlsx` is rebuilt by `excel-update`. You may type in:

- Configuration: the Value column (yellow cells).
- Watchlist: add rows and notes.
- Portfolio_Action_Log: User_Executed, Actual_Execution_Price, Outcome.

Those entries are read back before each rebuild, and the previous file is kept in
`output\backups\`. Anything typed elsewhere is replaced on the next rebuild. Close the workbook
before running `excel-update`.

## Second machine

```powershell
git clone https://github.com/Sahilbhirud81/stock-intel.git
cd stock-intel
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

Run `sync` before and after working on either machine. If both machines changed the same file,
sync stops and shows the conflict; nothing is overwritten.

## Troubleshooting

| Problem | Cause and fix |
|---|---|
| `git` not recognised | Open a new terminal, or use the full path under `%LOCALAPPDATA%\Programs\Git\cmd`. |
| sync says REFUSED | The GitHub repo is public. Make it private. |
| A day's prices are missing | The exchange had not published yet; run `prices-update` later. |
| `excel-update` fails with permission error | The workbook is open in Excel. Close it. |
| Deep dive says AI narrative not available | Claude Code is not logged in on this PC; run `claude` once. |
| File UNMATCHED on import | Rename the export to the NSE symbol. |

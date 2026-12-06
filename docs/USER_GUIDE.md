# User guide

All commands: `.venv\Scripts\python -m stockintel <command>` from the project folder, with
`$env:PYTHONPATH = "src"` set first. The app: `.venv\Scripts\streamlit run app\app.py`.

## Daily use

One command does everything: `daily-report`. It downloads new prices and index closes, refreshes
the universe, scans the market, rebuilds the Excel workbook and exports, writes the post-market
report and syncs with GitHub. `daily-report --pre` writes the short pre-market note.

To run it automatically, run `scripts\register_tasks.ps1` once, on one machine only. The tasks
run only while that PC is on.

## Getting research actions (BUY / ADD / HOLD / EXIT)

Every holding shows WAIT until its financial statements are loaded. To load them:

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

Recording purchases and sales is not built yet. `data\portfolio\baseline_holdings.csv` is the
original record and must stay as it is, so do not edit it by hand. Until a transactions file
exists, tell Claude Code about a trade and ask for the holdings to be updated.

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

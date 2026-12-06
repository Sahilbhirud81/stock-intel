// Rewritten by Claude during the build, and later by the app's own jobs.
// progress.html reloads every 5 seconds and reads this file.
window.PROGRESS = {
  updated: "2026-12-06 (session 1)",
  machine: "This system (H:\\stock-intel)",
  now: "Stage 1 is built and tested on this machine. Waiting on you: make the GitHub repo private so the data can be pushed and synced.",
  stages: [
    {
      name: "Stage 1: Foundation and portfolio",
      tasks: [
        { t: "Project folder and live progress page", s: "done" },
        { t: "Local Git repo in H:\\stock-intel", s: "done" },
        { t: "First push to GitHub", s: "done" },
        { t: "Import 31 holdings and reconcile with broker totals", s: "done" },
        { t: "NSE/BSE security universe (5,794 ISINs) and identity check of all 31 holdings", s: "done" },
        { t: "Daily price ingestion: 290 trading days, 3 Oct 2025 to 4 Dec 2026", s: "done" },
        { t: "Technical indicators with inferred split/bonus adjustment", s: "done" },
        { t: "Portfolio Excel report", s: "done" },
        { t: "Portfolio pages in the app (4 pages)", s: "done" },
        { t: "Tests (27 passing)", s: "done" },
        { t: "Two-way sync with the second machine", s: "blocked", note: "Command is written but refuses to push: the GitHub repo is PUBLIC. Make it private. Not yet tested end to end." }
      ]
    },
    {
      name: "Stage 2: Market-wide scan",
      tasks: [
        { t: "Fundamentals provider", s: "blocked", note: "Your decision: free official filings only, or a paid provider" },
        { t: "Growth, OPM and EPS scanners", s: "todo" },
        { t: "Scoring model and sector engine", s: "todo" },
        { t: "Rounding-bottom and other pattern detectors", s: "todo" },
        { t: "Full 32-sheet workbook", s: "todo" }
      ]
    },
    {
      name: "Stage 3: Research layer",
      tasks: [
        { t: "Announcements and results monitoring", s: "todo" },
        { t: "Quarterly, concall and order-book analysis (Claude API)", s: "blocked", note: "Needs a Claude API key" },
        { t: "BUY / ADD / HOLD / EXIT decision engine", s: "todo" }
      ]
    },
    {
      name: "Stage 4: Automation and validation",
      tasks: [
        { t: "Pre-market and post-market scheduled jobs", s: "todo" },
        { t: "Telegram and email alerts, backups", s: "todo" },
        { t: "Backtesting", s: "todo" },
        { t: "Remaining app pages and documentation", s: "todo" }
      ]
    }
  ],
  log: [
    { time: "session 1", text: "Created the project folder and this progress page." },
    { time: "session 1", text: "Checked the system: Python 3.13, Docker and Git present." },
    { time: "session 1", text: "Agreed design: data stored as files in Git, DuckDB instead of Postgres, sync in both directions." },
    { time: "session 1", text: "Moved the project to H:\\stock-intel and initialised the Git repo with GitHub as the remote." },
    { time: "session 1", text: "First push done by you. Check showed the GitHub repo is public, so no holdings have been pushed." },
    { time: "session 1", text: "Holdings imported: 31 of 31, totals match the broker within rounding (invested differs by Rs 0.04)." },
    { time: "session 1", text: "Universe built: 5,794 ISINs. All 31 holdings matched to a company and ISIN." },
    { time: "session 1", text: "Price backfill finished. Found and fixed: weekend special sessions were skipped; BSE returns a web page on holidays." },
    { time: "session 1", text: "Found exchange files are not split-adjusted. Rewrote adjustment to infer splits; KMEW (2 splits) and RAMRAT (1) now correct." },
    { time: "session 1", text: "Excel report generated and read back. All 4 app pages load without errors. 27 tests passing." }
  ]
};

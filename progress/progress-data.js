// Rewritten by Claude during the build, and later by the app's own jobs.
// progress.html reloads every 5 seconds and reads this file.
window.PROGRESS = {
  updated: "2026-12-06 (session 1)",
  machine: "This system (G:\\stock-intel)",
  now: "Waiting for your go-ahead and two decisions before stage 1 starts.",
  stages: [
    {
      name: "Stage 1: Foundation and portfolio",
      tasks: [
        { t: "Project folder and live progress page", s: "done" },
        { t: "Install Git and create the repo", s: "blocked", note: "Git is not installed on this system" },
        { t: "Choose where sync pushes to (private GitHub or USB/shared folder)", s: "blocked", note: "Your decision" },
        { t: "Two-way sync command", s: "todo" },
        { t: "NSE/BSE security master ingestion", s: "todo" },
        { t: "Daily price (bhavcopy) ingestion", s: "todo" },
        { t: "Import 31 holdings and reconcile with broker totals", s: "todo" },
        { t: "Technical indicators", s: "todo" },
        { t: "Portfolio page in the app", s: "todo" },
        { t: "Portfolio Excel sheets", s: "todo" },
        { t: "Tests", s: "todo" }
      ]
    },
    {
      name: "Stage 2: Market-wide scan",
      tasks: [
        { t: "Fundamentals provider", s: "todo" },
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
        { t: "Quarterly, concall and order-book analysis (Claude API)", s: "todo" },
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
    { time: "session 1", text: "Created G:\\stock-intel and this progress page." },
    { time: "session 1", text: "Checked the system: Python 3.13 and Docker present; Git missing." },
    { time: "session 1", text: "Agreed design: data stored as files in Git, DuckDB instead of Postgres, sync in both directions." }
  ]
};

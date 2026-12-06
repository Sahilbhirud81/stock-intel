// Rewritten by Claude during the build, and later by the app's own jobs.
// progress.html reloads every 5 seconds and reads this file.
window.PROGRESS = {
  updated: "2026-12-06 (session 1)",
  machine: "This system (H:\\stock-intel)",
  now: "Stage 1 done and synced to GitHub. Price-based half of stage 2 done. Next: the 32-sheet workbook, then fundamentals (needs your decision).",
  stages: [
    {
      name: "Stage 1: Foundation and portfolio",
      tasks: [
        { t: "Project folder and live progress page", s: "done" },
        { t: "Git repo, private GitHub remote", s: "done" },
        { t: "Import 31 holdings and reconcile with broker totals", s: "done" },
        { t: "NSE/BSE security universe (5,794 ISINs) and identity check of all 31 holdings", s: "done" },
        { t: "Daily price ingestion: 290 trading days, 3 Oct 2025 to 4 Dec 2026", s: "done" },
        { t: "Technical indicators with inferred split/bonus adjustment", s: "done" },
        { t: "Portfolio Excel report", s: "done" },
        { t: "Portfolio pages in the app", s: "done" },
        { t: "Two-way sync command", s: "doing", note: "Push from this machine works. Pull on the second machine not yet tried." }
      ]
    },
    {
      name: "Stage 2: Market-wide scan",
      tasks: [
        { t: "NSE index closes (290 days) and industry classification (751 companies)", s: "done" },
        { t: "Market-wide technical scan: 5,053 eligible, 1,394 liquid and scored", s: "done" },
        { t: "Rounding-bottom detector", s: "done", note: "" },
        { t: "Sector momentum ranking (38 sectors, score out of 45)", s: "done" },
        { t: "App pages: Sector Intelligence, Market Scan, Rounding Bottom Scanner", s: "done" },
        { t: "Other chart patterns (cup and handle, double bottom, triangles, flags)", s: "todo" },
        { t: "Full 32-sheet workbook", s: "todo" },
        { t: "Fundamentals provider", s: "blocked", note: "Your decision: free official filings only, or a paid provider" },
        { t: "Growth, OPM and EPS scanners; fundamental and overall scores", s: "blocked", note: "Needs fundamentals" }
      ]
    },
    {
      name: "Stage 3: Research layer",
      tasks: [
        { t: "Announcements and results monitoring", s: "todo" },
        { t: "Quarterly, concall and order-book analysis (Claude API)", s: "blocked", note: "Needs a Claude API key" },
        { t: "BUY / ADD / HOLD / EXIT decision engine", s: "blocked", note: "Needs fundamentals" }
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
    { time: "session 1", text: "Created the project, progress page and Git repo in H:\\stock-intel." },
    { time: "session 1", text: "Holdings imported: 31 of 31, totals match the broker within rounding." },
    { time: "session 1", text: "Universe built: 5,794 ISINs. All 31 holdings matched to a company and ISIN." },
    { time: "session 1", text: "Price backfill finished. Fixed: weekend special sessions were skipped; BSE returns a web page on holidays." },
    { time: "session 1", text: "Exchange files are not split-adjusted. Adjustment now inferred; KMEW (2 splits) and RAMRAT (1) correct." },
    { time: "session 1", text: "Excel report generated. Repo made private by you; first data push done through the sync command." },
    { time: "session 1", text: "NSE index closes and industry classification downloaded with no errors." },
    { time: "session 1", text: "First market scan: 5,053 eligible equities, 1,394 scored, 2,700 illiquid, 817 with short history." },
    { time: "session 1", text: "Rounding-bottom rules tightened after wrong labels on real results (V shapes, stale retests)." },
    { time: "session 1", text: "Sector ranking live: Healthcare, Real Estate and Private Banks lead on momentum. 42 tests passing; all 7 app pages load." }
  ]
};

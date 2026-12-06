// Rewritten by Claude during the build. The app's own jobs write job-status.js.
// progress.html reloads every 5 seconds and reads both files.
window.PROGRESS = {
  updated: "2026-12-06 (session 1)",
  machine: "This system (H:\\stock-intel)",
  now: "Working system in place. Research actions need you to drop screener.in exports into inbox\\screener; until then every holding shows WAIT.",
  stages: [
    {
      name: "Stage 1: Foundation and portfolio",
      tasks: [
        { t: "Project, private GitHub repo, live progress page", s: "done" },
        { t: "Import 31 holdings and reconcile with broker totals", s: "done" },
        { t: "NSE/BSE universe (5,794 ISINs); all 31 holdings identified", s: "done" },
        { t: "Daily prices: 290 trading days", s: "done" },
        { t: "Technical indicators with inferred split/bonus adjustment", s: "done" },
        { t: "Two-way sync command", s: "doing", note: "Push from this machine works. Pull on the second machine not yet tried." },
        { t: "Recording new purchases and sales", s: "todo" }
      ]
    },
    {
      name: "Stage 2: Market-wide scan",
      tasks: [
        { t: "Index closes and industry classification", s: "done" },
        { t: "Market-wide technical scan (5,053 eligible, 1,394 scored)", s: "done" },
        { t: "Rounding-bottom detector", s: "done" },
        { t: "Sector momentum ranking (score out of 45)", s: "done" },
        { t: "Financial engine: growth, OPM, EPS, ROE, ROCE, red flags, 100-point score", s: "done", note: "" },
        { t: "32-sheet workbook and 6 focused exports", s: "done" },
        { t: "Financial statements for your holdings", s: "blocked", note: "Needs you: export each company from screener.in into inbox\\screener" },
        { t: "Financial statements for the whole market", s: "blocked", note: "No free legitimate source; needs a paid data provider" },
        { t: "Other chart patterns (cup and handle, double bottom, triangles, flags)", s: "todo" }
      ]
    },
    {
      name: "Stage 3: Research layer",
      tasks: [
        { t: "BUY / ADD / HOLD / EXIT rule engine with price levels", s: "done" },
        { t: "AI research notes through Claude Code (no API key)", s: "done" },
        { t: "Concall, results and order-book review of documents you supply", s: "doing", note: "Built; not yet run on a real document" },
        { t: "Automatic download of announcements, results and transcripts", s: "blocked", note: "Exchange website access was blocked by a safety guard; no alternative source yet" },
        { t: "Order-book table, guidance tracker, news table", s: "todo" }
      ]
    },
    {
      name: "Stage 4: Automation and validation",
      tasks: [
        { t: "daily-report pipeline (data, scan, workbook, report, sync)", s: "done" },
        { t: "Pre-market and post-market written reports", s: "done" },
        { t: "Windows Task Scheduler scripts", s: "doing", note: "Written; you run scripts\\register_tasks.ps1 once on one machine" },
        { t: "Documentation: calculations and user guide", s: "done" },
        { t: "Telegram and email alerts", s: "todo" },
        { t: "Backtesting", s: "todo" },
        { t: "Docker packaging", s: "todo" }
      ]
    }
  ],
  log: [
    { time: "session 1", text: "Stage 1 built: holdings, universe, prices, technicals, Excel, app, sync." },
    { time: "session 1", text: "Price-based stage 2 built: indices, market scan, rounding bottom, sector ranking." },
    { time: "session 1", text: "Claude Code non-interactive mode tested: works with the existing login, no API key." },
    { time: "session 1", text: "Reading results from NSE/BSE websites was blocked by a safety guard. Not worked around." },
    { time: "session 1", text: "Built importer for screener.in company exports, financial engine, red flags and 100-point score." },
    { time: "session 1", text: "Built rule-based BUY/ADD/HOLD/EXIT engine. All 31 holdings show WAIT until statements are imported." },
    { time: "session 1", text: "Real AI deep dive generated for Gland Pharma; it stayed within the stored facts." },
    { time: "session 1", text: "32-sheet workbook generated and opened in Excel: 32 sheets, formulas calculate, 4 dashboard charts." },
    { time: "session 1", text: "daily-report pipeline ran end to end with every step succeeding." }
  ]
};

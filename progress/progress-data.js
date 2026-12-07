// Rewritten by Claude during the build. The app's own jobs write job-status.js.
// progress.html reloads every 5 seconds and reads both files.
window.PROGRESS = {
  updated: "2026-12-07 (session 3)",
  machine: "This system (H:\\stock-intel)",
  now: "New: AI Portfolio Review (buy more / hold / partial sell / reduce / exit for every holding, with conclusion, order book and future growth), Ask the AI about any company, and the Keep on Eye list. Start with Run Application.bat.",
  stages: [
    {
      name: "Stage 1: Foundation and portfolio",
      tasks: [
        { t: "Project, private GitHub repo, live progress page", s: "done" },
        { t: "Import 31 holdings and reconcile with broker totals", s: "done" },
        { t: "NSE/BSE universe (5,794 ISINs); all 31 holdings identified", s: "done" },
        { t: "Daily prices: 449 trading days (Feb 2025 to 4 Dec 2026)", s: "done" },
        { t: "Technical indicators with inferred split/bonus adjustment", s: "done", note: "Unexplained price jumps are now flagged and those stocks are not scored" },
        { t: "Recording purchases, sales, splits and bonuses (trade command, FIFO lots)", s: "done" },
        { t: "Two-way sync command", s: "doing", note: "Push from this machine works. Pull on the second machine not yet tried." }
      ]
    },
    {
      name: "Stage 2: Market-wide scan",
      tasks: [
        { t: "Index closes and industry classification", s: "done" },
        { t: "Market-wide technical scan (5,053 eligible, 1,390 scored)", s: "done" },
        { t: "Rounding-bottom detector", s: "done" },
        { t: "Eight more chart patterns (double bottom, cup and handle, triangles, flag, flat base, inverse head and shoulders, higher highs/lows)", s: "done" },
        { t: "Sector momentum ranking (score out of 45)", s: "done" },
        { t: "Financial engine: growth, OPM, EPS, ROE, ROCE, red flags, 100-point score", s: "done" },
        { t: "32-sheet workbook and 6 focused exports", s: "done" },
        { t: "Financial statements for your holdings", s: "blocked", note: "Needs you: export each company from screener.in into inbox\\screener. Importer is tested only on a made-up file so far" },
        { t: "Financial statements for the whole market", s: "blocked", note: "No free legitimate source; needs a paid data provider" }
      ]
    },
    {
      name: "Stage 3: Research layer",
      tasks: [
        { t: "BUY / ADD / HOLD / EXIT rule engine with price levels", s: "done" },
        { t: "Chart-rule action for every holding even without financial statements (no more blanket WAIT)", s: "done" },
        { t: "Golden cross / death cross and volume signals for holdings and the whole market", s: "done" },
        { t: "Sector and line of business for all 31 holdings", s: "done" },
        { t: "AI analyst view with web research: action, reasons, results, concall, news with source links", s: "done" },
        { t: "AI research notes through Claude Code (no API key)", s: "done" },
        { t: "Final view for every holding: conclusion, order book, future growth, valuation, multibagger case", s: "done" },
        { t: "Whole-portfolio AI review: buy more, hold, partial sell, reduce, exit, ranked", s: "done" },
        { t: "Ask the AI about any NSE/BSE company (app page and ask command)", s: "done" },
        { t: "Keep on Eye: timing shortlist from the scan, each researched by the AI", s: "done", note: "12 companies; valuation is checked only for the shortlist because whole-market financials are not available" },
        { t: "Concall, results and order-book review of documents you supply", s: "doing", note: "Works on a made-up test document; not yet run on a real one" },
        { t: "Order-book and concall tables in the workbook", s: "done", note: "Filled from documents you review; empty until then" },
        { t: "Automatic download of announcements, results and transcripts", s: "blocked", note: "Exchange website access was blocked by a safety guard; no alternative source" },
        { t: "News table", s: "done", note: "Filled by the AI review's web search, each row with a source link. Not an official feed" }
      ]
    },
    {
      name: "Stage 4: Automation and validation",
      tasks: [
        { t: "daily-report pipeline (data, scan, workbook, report, notify, sync)", s: "done" },
        { t: "Pre-market and post-market written reports", s: "done" },
        { t: "Backtesting of 3 price signals (11,900 trades, costs, Nifty 50 benchmark)", s: "done", note: "Under 2 years of history: weak evidence. Fundamentals-based strategies not tested" },
        { t: "Telegram and email alerts", s: "doing", note: "Built; not sent for real yet. Needs you: copy .env.example to .env and fill it in" },
        { t: "Windows Task Scheduler scripts", s: "doing", note: "Written; you run scripts\\register_tasks.ps1 once on one machine" },
        { t: "Docker packaging", s: "done", note: "Tested: image builds, app serves on port 8501, 102 tests pass inside the container" },
        { t: "HTML dashboard page (dashboard\\dashboard.html) and one-click start script", s: "done" },
        { t: "Documentation: calculations and user guide", s: "done" },
        { t: "Automated tests: 128 passing", s: "done" },
        { t: "Run Application.bat and Stop Application.bat", s: "done" }
      ]
    }
  ],
  log: [
    { time: "session 1", text: "Stage 1 built: holdings, universe, prices, technicals, Excel, app, sync." },
    { time: "session 1", text: "Price-based stage 2 built: indices, market scan, rounding bottom, sector ranking." },
    { time: "session 1", text: "Claude Code non-interactive mode tested: works with the existing login, no API key." },
    { time: "session 1", text: "Reading results from NSE/BSE websites was blocked by a safety guard. Not worked around." },
    { time: "session 1", text: "Built importer for screener.in exports, financial engine, red flags, 100-point score, decision engine." },
    { time: "session 1", text: "32-sheet workbook generated and opened in Excel. daily-report pipeline ran end to end." },
    { time: "session 2", text: "Trade recording added: buy, sell, split, bonus with FIFO lots. Baseline file is never changed." },
    { time: "session 2", text: "Eight chart-pattern detectors added and wired into the scan, workbook and app." },
    { time: "session 2", text: "Price history extended back to February 2025 (449 trading days)." },
    { time: "session 2", text: "Backtest built. First run showed fake -95% losses from a split plus bonus on one day; adjustment fixed and unexplained jumps are now excluded." },
    { time: "session 2", text: "Order-book and concall table extraction built; tested on a made-up document: bids and MoUs were kept out of the order book." },
    { time: "session 2", text: "Telegram/email notifications and Docker files written. Docker untested." },
    { time: "session 2", text: "102 tests pass; all 11 app pages load; daily pipeline ran with every step succeeding." },
    { time: "session 2", text: "Docker Desktop started and the Docker setup tested end to end. It works." },
    { time: "session 2", text: "HTML dashboard page built; app and dashboard started." },
    { time: "session 2", text: "Replaced blanket WAIT with chart-rule actions; added crossover and volume signals and sectors for all holdings." },
    { time: "session 2", text: "AI analyst review with web research built and run on the holdings: results, concall reports and news with source links." },
    { time: "session 3", text: "Run/Stop .bat files added; first-run setup tested on a copy without the Python environment." },
    { time: "session 3", text: "concalls.in checked: it is an upload-a-PDF tool, not a library. Its fields were built into the AI review instead." },
    { time: "session 3", text: "All 31 holdings re-reviewed with conclusion, order book and future growth; whole-portfolio review, Ask the AI and Keep on Eye built and run." },
    { time: "session 2", text: "Still optional for you: screener.in exports (adds a financial-statement check) and Telegram/email details for alerts." }
  ]
};

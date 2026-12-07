# Calculations

Every figure the app shows is computed by the code in `src/stockintel`. This file states the
rules. Missing data never scores positively; growth on a zero or negative base is shown as not
meaningful rather than as a number.

## Financial formulas (`fincalc.py`)

| Measure | Formula | Not meaningful when |
|---|---|---|
| Growth % | (current / previous - 1) x 100 | previous is zero or negative |
| CAGR % | ((ending / beginning) ^ (1 / years) - 1) x 100 | either value is zero or negative |
| OPM % | operating profit / revenue x 100 | revenue is zero or negative |
| OPM change | current OPM - earlier OPM, in percentage points | either is missing |
| ROE % | net profit / average shareholders' equity x 100 | average equity is zero or negative |
| ROCE % | EBIT / average (equity + borrowings) x 100 | capital employed is zero or negative |
| Debt-to-equity | borrowings / equity | equity is zero or negative |
| Interest coverage | EBIT / interest | interest is zero |

Derived statement lines: operating profit = sales + change in inventory - (raw material, power
and fuel, other manufacturing, employee, selling and admin, other expenses). EBITDA = operating
profit + other income. EBIT = profit before tax + interest. EPS = net profit / bonus-adjusted
shares. Free cash flow is not calculated (capital expenditure is not in the source).

For companies NSE classifies as Financial Services, OPM, ROCE, debt-to-equity, interest coverage
and working-capital days are not calculated, because interest is an operating cost for them.

## Red flags (`fundamentals.red_flags`)

- Profit rose while operating cash flow fell more than 20%.
- Negative operating cash flow in 2 or more of the last 3 years.
- Operating cash flow under 50% of net profit over 3 years.
- Receivables or inventory grew more than 25% and at least 15 points faster than revenue.
- Debt up more than 25% with debt-to-equity above 1.
- Interest coverage below 2.
- Operating margin fell 3 years in a row, by 2 points or more in total.
- Bonus-adjusted share count rose more than 3% in 2 or more of the last 3 years.
- Negative shareholders' equity.

Not checked (no data source): auditor resignations, promoter pledging, management changes,
related-party transactions.

## Research score, 100 points (`fundamentals.score`)

| Parameter (10 each) | Scoring |
|---|---|
| Revenue growth | 3-year CAGR: 20%+ = 10, 15%+ = 8, 10%+ = 6, 5%+ = 3 |
| OPM improvement | Year-on-year change in quarterly OPM: +3 points = 10, +1 = 7, 0 = 5, -1 = 2 |
| EPS growth | 3-year CAGR: 25%+ = 10, 18%+ = 8, 12%+ = 6, 5%+ = 3 |
| Net profit growth | Same ladder as EPS |
| ROE and ROCE | Average of each: 25%+ = 10, 20%+ = 8, 15%+ = 6, 10%+ = 3 (ROE only for financial companies) |
| Order book | Always 0: no order-book data source |
| Debt and cash flow | Debt-to-equity up to 0.3 = 5, 0.7 = 4, 1 = 3, 2 = 1; 3-year cash flow to profit 0.9+ = 5, 0.7+ = 4, 0.5+ = 2 |
| Sector growth | Sector momentum score / 45 x 10 |
| Technical strength | Technical score / 10 |
| Valuation and governance | PEG (P/E over 3-year EPS CAGR) up to 1 = 5, 1.5 = 4, 2 = 2; governance 5 points always 0 (no data) |

The maximum attainable today is 85, because order book and governance have no data. The
fundamental score is the six financial parameters rescaled to 100. A score ranks companies; it is
not a probability of any return.

## Technical score, 100 points (`scan.technical_score`)

Trend 30 (close above 200-day average 10, above 50-day 10, 50-day above 200-day 10); relative
strength 25 (percentile of 6-month return among scored stocks); momentum 15 (RSI 50 to 70 = 10,
70 to 80 = 5, 40 to 50 = 4; MACD above signal = 5); distance from 52-week high 15 (within 5% = 15,
15% = 10, 25% = 5); volume 10 (1.5x average on an up day = 10, at or above average = 5); ADX 25+ = 5.

Stocks need 200 trading days of history and median daily turnover of Rs 1 crore to be scored.

## Sector score, 45 of 100 points (`sectors.analyse`)

Price momentum 20 (average percentile of 1, 3 and 6-month index returns), relative strength 15
(percentile of 3-month return relative to Nifty 500), breadth 10 (share of the industry's
constituents above their 200-day average). Earnings growth, long-term industry growth, government
support and valuation (55 points) are not measured.

## Split and bonus adjustment (`prices.detect_action_ratio`)

Exchange price files are unadjusted. An adjustment is inferred when the overnight gap
(open / previous close) matches a common ratio: with an ISIN change, a fall of 10% or more within
12% of a common ratio; without one, only falls beyond 28% within 8% of a ratio of 2/3 or less.
Small bonus issues and demergers are not detected.

With an ISIN change and a fall of more than 40% that matches no common ratio (for example a split
and a bonus on the same day), the gap itself is used as the ratio. That is approximate: it is wrong
by whatever the share really moved overnight.

A gap below 0.65 or above 1.5 that was not adjusted is flagged (`adj_suspect`). The scan marks such
a stock "Price data needs checking" and does not score it; the backtest drops any trade whose
signal window or holding period contains one.

## Rounding bottom (`patterns.rounding_bottom`)

See the function's docstring for the six rules. Target = neckline + (neckline - base low).
Invalidation = lowest low of the last 20 days. Both are scenarios, not forecasts.

## Other chart patterns (`patterns.detect_all`)

Double bottom, cup and handle, ascending triangle, symmetrical triangle, bullish flag, flat base
(rectangle breakout), higher highs and higher lows, inverse head and shoulders. Each is built from
swing highs and lows (`patterns.pivots`); the exact rules are in each function's docstring. Status
is Forming, Near Breakout (within 3% below the level) or Breakout (close above the level). Target is
the measured move and invalidation is the pattern's low: scenarios, not forecasts. Confidence is a
0-100 rule score for how cleanly the shape fits, not a probability of success. Illiquid stocks are
not checked.

## Backtest (`backtest`)

Signals, each using only data up to the signal day's close:

- BRK: close above the highest close of the previous 60 days, volume at least 1.5x the 20-day
  average, close above the 200-day average.
- TRD: close crosses above the 50-day average while the 50-day is above the 200-day.
- RB: rounding bottom reaching "Breakout Confirmed" (checked every 5 trading days).

Liquidity: median turnover of the 20 days before the signal at least Rs 1 crore. Entry: next
trading day's open. Exit: close after 21, 63, 126 or 250 trading days. A horizon that has not been
reached yet is not counted. Cost: 0.4% per round trip. Benchmark: Nifty 50 price index over the
same dates. At most one signal per strategy per stock in 20 trading days. All NSE symbols in the
stored files are tested, including ones that later stopped trading (last available close is used,
marked "Exit data missing").

Limits: under two years of history and one market phase; no dividends on either side; a fixed cost
instead of real slippage and impact, which understates the cost in small stocks; overlapping trades
are not a portfolio, so averages are per trade and not a portfolio return; a renamed symbol looks
like a stock that stopped trading; fundamentals-based strategies are not tested.

## Research action (`decisions.decide`)

See the module docstring for the ordered rules. Profit or loss on the position is never an input.

Without financial statements, `decisions.price_only` is used (first match wins): above your maximum
weight -> PARTIAL PROFIT BOOKING; downtrend with a death cross in the last 30 trading days or selling
volume -> REDUCE; downtrend -> HOLD WITH CAUTION; uptrend but stretched (RSI above 75 or 25% above the
50-day average) -> HOLD; uptrend, 50-day above 200-day, within 5% of the 50-day average and no selling
volume -> ADD; other uptrend -> ADD ON CORRECTION; mixed trend with a death cross or selling volume ->
HOLD WITH CAUTION; otherwise HOLD. Price alone never produces EXIT.

## Crossovers and volume (`signals.analyse`)

Golden cross: 50-day average moves above the 200-day. Death cross: the reverse. "Recent" = within 30
trading days. Approaching: 50-day within 2% below the 200-day and closer than 10 days earlier.
Buying or selling surge: in the last 5 days, a day with volume at least 2x the average of the 20 days
before it, on a rising or falling close. Otherwise, volume on rising days against falling days over 20
days: 1.5x or more = heavier on rising days; 0.67x or less = heavier on falling days.

## AI analyst view (`ai.review_one`)

Not a calculation. Claude Code is given the price facts (not your share count or cost) and may search
the web. Its answer is kept only if the action is one of the eight allowed, and each result, concall
and news item is kept only if it carries a source link. Confidence defaults to Low if not stated.

## Final view, portfolio review, Ask and Keep on Eye

- **Final view** (per holding): conclusion (opinion), order book and future growth (each kept only with a
  source link, or stated as "Not applicable: ..." / "Not found").
- **Valuation**: Cheap / Fair / Expensive / Not found, kept only with a source link. **Multibagger case**:
  High / Medium / Low / Not enough evidence; any other label becomes "Not enough evidence". It is a judgement.
- **Portfolio review**: one AI pass over the stored per-holding reviews, with no web access. It may only use
  holdings that exist and the allowed actions; a holding it misses keeps its own stock-level action; a holding
  never reviewed gets WAIT. Share counts and cost are not sent.
- **Ask**: company matched by exact NSE symbol or BSE code, else by all words of the name (most traded
  first). Owned companies use the holding actions; others use BUY, BUY ON DIPS, KEEP ON EYE, AVOID. A
  malformed answer is requested once more; a failed answer is never saved.
- **Keep on Eye shortlist**: status Screened; liquidity Liquid or Moderate; trend "Uptrend" or "Above 200 DMA,
  mixed"; not owned; price at most 12% above the 50-day average; RSI under 75. Timing points: golden cross in
  the last 30 trading days 3 (approaching 2); pattern near breakout 3 (breakout 2); rounding-bottom breakout
  confirmed or retest 3; buying volume bias 1; at or within 5% of the 52-week high 1. At least 3 points; at most
  2 per industry; ranked by points then technical score; top 12 researched.
- **Keep on Eye order**: verdict (BUY, BUY ON DIPS, KEEP ON EYE, AVOID), then multibagger case, then
  valuation, then timing points, then technical score.

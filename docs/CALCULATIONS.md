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

## Rounding bottom (`patterns.rounding_bottom`)

See the function's docstring for the six rules. Target = neckline + (neckline - base low).
Invalidation = lowest low of the last 20 days. Both are scenarios, not forecasts.

## Research action (`decisions.decide`)

See the module docstring for the ordered rules. Profit or loss on the position is never an input.

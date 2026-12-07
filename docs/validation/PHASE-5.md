# Analytics Studio validation

The phase begins at P5-01. See the [research results contract](../RESEARCH-ENGINE.md), [task tracker](../../TASKS.md#phase-5--analytics-studio) and [roadmap](../ROADMAP.md).

## P5-01 — Metric calculation registry

The reference worker calculated all five existing result metrics through registry version 1 and persisted the version with the result. Reopening the verified result returned matching definitions. For an independent ledger with starting equity 10, final equity 11.5, four fills and fees of 0.08, the calculations preserved exact return 3/20 and drawdown 1/5. Zero starting equity kept the relative metrics unavailable.

The locked native Foundation gate with isolation tests enabled passed 225 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-02 — Return and profitability analysis

The six-candle reference fixture settled five fills with 1% fees and ended with an open position. An independent quote ledger expected 1.92 realized P&L, 0.97 unrealized P&L, 2.89 net P&L and 0.11 fees. The saved result matched exactly, including final equity 12.89 and return 289/1000. Native Results displayed the same P&L values in USDT. A version 1 result retained its original recorded metrics and definitions.

The locked native Foundation gate with isolation tests enabled passed 227 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-03 — Risk-adjusted performance metrics

An independent calculation for +1%, −1% and +2% returns matched the annualised volatility, Sharpe and Sortino to nine decimal places. Flat marks produced zero volatility and unavailable ratios. A duplicate mark and a gap were excluded from sampling. A standard worker replay recorded registry version 3, observation count and undefined ratios. Native Results showed all three measures and the eligible return count for the six-candle profitability fixture.

The locked native Foundation gate with isolation tests enabled passed 230 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-04 — Drawdown analysis

The hand-calculated equity trace matched exact depths and peak, trough and recovery timestamps. The reference buy-and-hold replay stored a deepest 20% drawdown recovered after two minutes and a later open episode. Native Results displayed both episodes, the deepest timestamps and the longest observed duration. A flat or empty trace generated no episodes, and a zero starting-equity trace kept maximum drawdown unavailable.

The locked native Foundation gate with isolation tests enabled passed 233 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-05 — Return distributions

The independent sample −10%, 0%, 10%, 20% produced quartiles −2.5%, 5% and 12.5%, with four observations distributed across the histogram. Flat and empty inputs used a single bucket and no buckets respectively. The saved distribution count matched the risk return count.

In native Results, a five-candle buy-and-hold fixture showed four returns, including one negative, one flat and two positive. Selecting the highest histogram interval displayed two returns and its bounds. The locked native Foundation gate with isolation tests enabled passed 236 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-06 — Trade expectancy and statistics

Independent fill ledgers verified scaling, partial exits, fee-inclusive breakeven trades and separate open inventory. A six-candle replay saved two winning round trips averaging 0.96 USDT and one open position. Native Results showed two completed trades, 100% win rate and 0.96 USDT expectancy. A fixture with losses verified exact win-rate and profit-factor ratios.

The locked native Foundation gate with isolation tests enabled passed 239 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-07 — Holding-period analysis

An independent scaled-position ledger verified completed durations of 9 and 4 ms, exact mean and median of 13/2 ms, and a separate open age of 11 ms. The replay fixture saved two one-minute completed positions, one minute of open position age and the per-trade durations. Native Results displayed the one-minute mean, median, shortest and longest values.

The locked native Foundation gate with isolation tests enabled passed 240 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-08 — Trade excursions

An independent scaled-position ledger reproduced +6 and −4 quote units, including the extrema timestamps, sample count and a separate open excursion. A ledger with one winning trade verified that an unobserved adverse move remains zero. The pinned replay verified fill and close sampling, with deliberately wide candle highs and lows leaving the recorded extrema unchanged. Native Results displayed +0.97 and −0.02 USDT for completed trades and +0.97 and −0.03 USDT for the open position.

The locked native Foundation gate with isolation tests enabled passed 242 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-09 — Winning and losing streaks

An independent fill ledger verified that flat trades break sequences, the earliest tied streak retains its exit order IDs, and the latest closed trade determines the latest streak. The pinned native replay displayed a longest winning streak of two, a longest losing streak of zero and a latest streak of two wins despite open inventory.

The locked native Foundation gate with isolation tests enabled passed 243 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-10 — Execution cost attribution

An independent partial-sale ledger reconciled 0.45 in fees, 0.44 in slippage and 0.89 in total execution costs. The reference-price gross gain of 4.00 equalled 3.11 of realized net P&L plus those observed costs. A pinned native Results replay displayed 0.0606 buy fees, 0.0495 sell fees, 0.06 buy slippage and 0.05 sell slippage, for 0.2201 USDT total. The displayed recent fills carried their individual fees and slippage.

The locked native Foundation gate with isolation tests enabled passed 243 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-11 — Exposure analysis

An independent ledger with partial sales and open inventory verified 180,000 invested milliseconds over 300,000 elapsed milliseconds. Three eligible equity marks produced a mean gross exposure of 0.416666666667 and peak of 3/4. Zero equity marks and a zero-duration run returned undefined ratios. Native Results displayed 3m of 6m in market across the pinned replay, a mean exposure of 9.88% and a peak of 31.03% over six marks. An independent calculation used the marked inventory and equity at each close to reproduce both percentages.

The locked native Foundation gate with isolation tests enabled passed 245 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-12 — Market regime classification

A deterministic price sequence classified its first twenty closes as warming up and its twenty-first as uptrend with low volatility. A later drop changed only the subsequent label to downtrend with high volatility. A flat sequence, missing candle and stale late close verified range, warm-up reset and unchanged previously published labels. The pinned native replay displayed two uptrend and low-volatility samples, twenty unclassified closes and the configured thresholds.

The locked native Foundation gate with isolation tests enabled passed 248 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-13 — Regime performance

An independent equity and trade ledger attributed a positive interval to its unclassified starting close and a negative interval and completed loss to the earlier uptrend entry. It skipped an interval with a source gap and verified zero-equity handling. The pinned native replay showed twenty unclassified intervals and one uptrend/low-volatility interval. Their counts sum to the 21 eligible return samples, and their marked P&L sums to 198.0198 USDT.

The locked native Foundation gate with isolation tests enabled passed 250 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-14 — Profit concentration

An independent ledger with 11 winning trades verified a largest-winner share of 10/37, top-five share of 31/37 and top-tenth share of 20/37. A large losing trade and an unfinished position contributed nothing to positive closed-trade P&L. Tied winners kept the earlier exit order. Native Results showed 1.92 USDT of positive P&L, a largest trade share of 50.52%, the combined 100% share, and individually ranked 0.97 and 0.95 USDT trades.

The locked native Foundation gate with isolation tests enabled passed 252 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-15 — Signal and rejection diagnostics

A pinned worker fixture reconciled three buy signals and one sell with one rejection, two fills and one cancellation. Reason filtering retained the end-of-data order ID and returned no rows for a mismatched outcome. The native zero-cash replay displayed six buy decisions, five insufficient-balance or size rejections and one end-of-data cancellation. Activating the rejection reason set the journal to the Rejected outcome and exposed the clear-reason control.

The locked native Foundation gate with isolation tests enabled passed 253 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-16 — Benchmark comparison

The independent whole-atom ledger reproduced a benchmark final equity of 36, net return of 4/5 and maximum drawdown of 1/3. The strategy ended at 18, producing −18 quote units of excess P&L and −9/10 excess return. Running buy and hold as the strategy returned zero excess. A one-candle replay recorded the unfilled benchmark entry as cancelled and a zero return on retained cash. Native Results displayed the 28.90% strategy return, 296.04% benchmark return and −267.14 percentage-point difference alongside benchmark costs and fills.

The locked native Foundation gate with isolation tests enabled passed 254 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-17 — Interactive trade inspector

The saved replay verified positional trade pages, a fill request with a nonzero offset by original order ID and an out-of-range trade rejection. The native Results walkthrough selected the first closed trade, showed its one-minute duration and 0.97 USDT net P&L, displayed the original buy and sell fills with fees and updated the Docked Inspector with the two observed excursions.

The locked native Foundation gate with isolation tests enabled passed 254 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-18 — Analytical charts

A 1,000-mark artifact retained both endpoints, a transient equity peak and the exact 1/2 drawdown trough within the 194-mark display bound. A same-timestamp fixture retained the last valuation and left drawdown undefined with zero starting cash. Native Results rendered both linked panes and the keyboard selector moved the crosshair to the 00:04 UTC mark, showing 10.95 USDT of equity and 0.18% drawdown.

The locked native Foundation gate with isolation tests enabled passed 256 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-19 — Virtualised trade tables

The window calculation covered edge offsets and overlapping ranges for a 125,000-row logical table. The pinned 150-candle native replay opened a 74-trade table, jumped to the final rows using the keyboard, selected trade 74 and showed its original fill IDs 147 and 148. Returning to the list restored the scroll position at the final trade. The native timestamps remained readable within the fixed row height.

The locked native Foundation gate with isolation tests enabled passed 257 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-20 — Multi-experiment comparison

Input tests verified canonical result IDs and exact starting-cash comparisons without floating-point conversion. The pinned native workflow added two saved results by ID. It displayed the same dataset and 10 USDT starting cash, identified the 100 versus 200 basis-point fee difference, and showed 28.90% versus 292.16% net returns with the original quote units and drawdowns.

The locked native Foundation gate with isolation tests enabled passed 259 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-21 — Deterministic research observations

Exact-ratio fixtures verified each of the four rules and confirmed identical output on repeat evaluation. Missing benchmark fills or a single winning trade suppressed the corresponding observations. Native Results showed the largest winner’s 50.52% share and the 267.14 percentage-point benchmark shortfall. Activating the profit concentration evidence link expanded the corresponding section and revealed the trades behind the observation.

The locked native Foundation gate with isolation tests enabled passed 261 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-22 — Metric definitions and contextual help

A legacy result with a single undefined return retained the matching definition and its zero-equity clause. An unsupported registry version returned no definitions. In native Results, the Drawdown definition control opened the metric selector at Maximum drawdown and displayed the registry version, formula, sampling, baseline and annualization rule.

The locked native Foundation gate with isolation tests enabled passed 262 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-23 — Historical chart links

The anchored reader found the exact candle across a Parquet row-group boundary and rejected an absent timestamp. The drawdown projection mapped the saved trough valuation to its original source candle. Native Results opened the first trade’s entry marker at 00:01 UTC and the deepest drawdown’s source marker at 00:03 UTC, one minute before its availability timestamp. The same walkthrough exposed shared React keys on two Results panels. Distinct keys removed the duplicate Return distribution sections on repeat verification.

The locked native Foundation gate with isolation tests enabled passed 262 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P5-24 — Research report exports

An independent report check recovered exact decimal values and ratio components from the CSV, matched the checksum to the versioned manifest and verified synthetic data provenance and the pinned result ID. A corrupted result produced no report, and repeat export rejected modified existing files. Native Results exported both files in an owner-only directory. Repeating the same export from a network-isolated command returned the same report directory and file checksums. The native report retained the fixture’s final equity of 12.89 USDT and exact net return of 289/1000.

The locked native Foundation gate with isolation tests enabled passed 264 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## Phase 5 exit gate

Analytics Studio passed on Arch Linux/Sway on 7 December 2026. Independent ledgers reconciled profitability, risk, trade statistics, execution costs, exposure and benchmark comparison. Native saved Results linked observations, decisions and trade fills to their evidence, opened the precise pinned candle for a trade and drawdown, compared two results, and produced a reproducible offline report. The report records the dataset, engine and strategy references and the rules used to express each metric. The phase uses the single-instrument historical spot reference path. Production fast-engine selection and equivalence remain Phase 6 work.

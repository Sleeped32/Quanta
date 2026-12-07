# Research Engine validation

## P3-01 — Simulation clock and events

All 42 network-isolated Python tests passed. Delayed closes arrived at their availability time, same-time closes preceded opens, equal-time closes retained source order and gaps emitted no events. Duplicate, unordered and incomplete inputs failed.

## P3-02 — Strategy runtime interface

All 44 offline research tests passed. A trusted fixture returned an exact-sized buy, an unsized sell and abstention. Future history failed before invoking the strategy. Invalid return types, zero, negative, floating-point and nonfinite quantities were rejected.

## P3-03 — Chronological market access

All 45 network-isolated Python tests passed. A published four-bar version replayed a delayed first candle after two newer bars; it could not displace either newer bar in the two-observation lookback. All snapshots respected the triggering cutoff and no observations were fabricated in the gap.

## P3-04 — Indicator warm-up

All 46 network-isolated research tests passed. A delayed first input held back a three-close indicator, the contiguous third bar produced its first result at 180000 ms, and a later gap restarted warm-up.

## P3-05 — Strategy evaluation

All 47 network-isolated research tests passed. On closes [1,3,2,2] with a two-bar window the evaluator produced warm-up, buy, sell and hold for the specified balances. A flat account emitted no sell.

## P3-06 — Simulated order lifecycle

All 48 offline Python tests passed. Pending orders ended once as filled, cancelled or rejected with stable IDs. Overlapping submissions, backwards transitions and repeated resolution failed without replacing the original intent.

## P3-07 — Market order execution

A 20-quote account bought exactly two units at a price of 10. Reprocessing the open produced no second fill.

## P3-08 — Execution timing

Tests covered early opens, a missing eligible open, an already missed open following delayed publication and end-of-data cancellation.

## P3-09 — Fees and slippage

A buy of two units at reference 10 with 100 bps slippage and fee filled at 10.10, gross 20.20, fee 0.21.

## P3-10 — Price and quantity rounding

A request for 2.09 units on a 0.1 step filled 2 units. Sub-step quantities failed before booking.

## P3-11 — Cash and asset accounting

Independent expected cash checkpoints matched 79.59, 91.35 and 103.11 across the buy and two sales.

## P3-12 — Position management

After a partial sale the remaining one unit carried 10.21 basis. Liquidation released all remaining basis with realized gain 3.11.

## P3-13 — Basic risk management

A two-unit buy against a one-unit position limit yielded position_limit with cash, basis and inventory untouched.

## P3-14 — Equity tracking

Following the two-unit buy, a mark of 11 produced equity 101.59; liquidation reconciled cash to initial capital plus 3.11 realized gain. All 52 offline research tests passed for the integrated settlement checkpoint.

## P3-15 — Protective exit policies

All 53 offline research tests passed. Independent threshold fixtures covered flat inventory, stop only, target only, neither level and both levels in one bar. A close-confirmed signal left the account unfilled until a subsequent eligible open.

## P3-16 — Decision tracing

A four-candle run recorded warm-up and three signals with stable order IDs. The final signal was cancelled as end of data. Delayed closes use the latest known market bar for valuation.

## P3-17 — Trade history

The fixture produced two fills linked to orders 1 and 2 and preserved the unfilled final order. The full result reproduced on a second run.

## P3-18 — Performance metrics

Independent equity checkpoints 100, 100, 80, 90 produced final equity 90, two fills, zero fees, net return -1/10 and maximum drawdown 1/5.

## P3-19 — Experiment configurations

All 55 offline Python tests passed. The configuration pinned a version, capital, indicator period, costs and optional exits. Invalid periods, costs and thresholds failed before replay.

## P3-20 — Backtesting worker

A fresh isolated interpreter replayed a pinned version offline, returned its result ID and exited. A cancellation marker caused exit code 2 and preserved the existing artifact.

## P3-21 — Result artifact persistence

All 56 network-isolated research tests passed. Two fresh processes produced the identical SHA-256 result ID, reopening returned the same metrics and byte corruption failed checksum validation.

## P3-22 — Strategy configuration interface

The network-isolated Sway Results view exposed the long-only close-versus-mean strategy and its adjustable period. The verified native run used period 20.

## P3-23 — Backtest configuration interface

A native click submitted the selected 1,440-candle version, 1000 starting cash and zero fee/slippage to the isolated worker and published a result.

## P3-24 — Initial results dashboard

The offline Sway process restarted and reopened result 8a24964c7be2db691b078b9033a82a4713f78499630237288740a8a75a3ab30e. It displayed 1,440 decisions, 127 simulated fills, final equity 1036.5642269, recent fill timestamps, and the pinned dataset. The native Foundation gate passed.

## P3-25 — Buy-and-hold benchmark

On the independent four-bar fixture a passive account bought four units at 5 and marked them at 9 for equity 36. The active account finished at 18. The real-data costed run produced benchmark equity 1042.89206142.

## P3-26 — Experiment reproducibility

Two fresh network-isolated workers reproduced result 4dc075f7fb3da77a62d6ec7b286f0ac2441b402044e9a162dae9503f6f07b018 from the pinned 1,440-row version with 1000 quote cash, SMA20, 10 bps fees and 5 bps slippage. Engine fingerprint was 46e76e8743d3993fcbbb93ffcc573d5994614316de5ba64257aad693b02d56c8.

## P3-27 — Independent financial reference tests

An independent decimal ledger used the public daily CSV open at each of 127 fill times. Adverse rounded prices, gross amounts and rounded fees matched every fill; cash and inventory remained nonnegative. Final equity matched 856.79635742 and fees matched 116.36115288. The independent hand fixture and all 57 offline research tests passed; the locked native Foundation gate passed.

## Phase 3 exit gate

**7 December 2026 · verified at `57fc6fe`.** The native Sway Results workspace, running with loopback-only networking, selected pinned real data and a trusted strategy, launched the worker, persisted the result and reopened it after restart. The final zero-cost build produced result `795d712ba015f74d7dd0d6782daae5f3149518f976c6ba469388a7fca755ffcd`. The separate costed replay reproduced byte-for-byte in two isolated workers. Independent decimal calculations using the public archive matched every fill and the terminal account. [Ledger](#p3-27--independent-financial-reference-tests)

Coverage is single-instrument long-only historical spot. Close-confirmed exits use an explicit conservative ambiguity policy. No intrabar trade ordering, queue position or depth model was verified.

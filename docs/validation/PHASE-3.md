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

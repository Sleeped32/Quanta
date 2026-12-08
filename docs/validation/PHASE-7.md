# Phase 7 verification

## P7-01 — Interactive historical replay runtime

A pinned minute fixture verified that a late candle closed after a newer candle became available, while closes at the same timestamp preceded the next open. The open payload contained only its price and time. Limit and start tests verified window boundaries. Native runtime tests verified that a new window revealed no events, that it exposed only the currently advanced event, that restart cleared the cursor, and that a late response could not replace a newer session.

The native Sway run opened the four-candle fixture with zero of eight events displayed. A single step showed only the first opening price. At the fifth event, the first candle closed at 00:03 UTC after the second candle closed at 00:02 UTC. Restart returned to zero events and cleared the table.

An initial locked gate exposed an intermittent profile lock on immediate queue reopen. Shutdown now explicitly releases the advisory lock after the worker and planner teardown. The saved-template reopen test passed in the rerun.

The completed locked Foundation gate passed 326 automated tests and the native Sway smoke check. Desktop-feature strict Clippy and the local Markdown link audit passed. The offline suite intentionally skips the live OpenCode Go discovery test. Vite reported its existing bundle-size and module-directive warnings.

## P7-02 — Playback controls and simulation clock

The fixed-clock fixture advances half an interval and pauses at 36 seconds of simulated time. A later tick while paused leaves both the clock and event cursor unchanged. Resuming at two intervals per second reveals the close at exactly 60 seconds, then stops. Manual stepping during play and unsupported speeds are rejected. A 250-event fixture verifies bounded catch-up, event order, recent-history bounds and completion at the final timestamp.

Native Sway playback paused at 00:01:18 UTC with two events revealed. A second screenshot 1.2 seconds later was pixel-identical. Resuming revealed all eight events and stopped at the final close at 00:04 UTC. The standalone speed change is covered by the fixed-clock test.

The locked Foundation gate passed 328 automated tests and native Sway smoke. Desktop-feature strict Clippy and the Markdown link audit passed. The existing Vite warnings remained, and the offline gate skipped the live OpenCode Go discovery case.

## P7-03 — Future-data visibility restrictions

The native fixture uses distinct high and volume values for a delayed close. After a newer candle has closed, the earlier candle and its sentinel values stay absent from the observed view. Native rejects a forward cursor query. After the delayed release, both candles are available and sorted by source open. A query for the prior prefix still returns its original observation set. Rewind empties the view and invalidates the former cursor. A separate fixture rejects same-time opens ordered before an available close and checks that the initial snapshot withholds the total and continuation flag.

In native Sway, the chart was empty after the first open. It showed only the second candle at 00:02 UTC, added the earlier candle when it became available at 00:03 UTC, and returned to an empty chart on restart.

The locked Foundation gate passed 330 automated tests and native Sway smoke. Desktop-feature strict Clippy and the local Markdown link audit passed. The existing Vite warnings remained, and the offline gate skipped the live OpenCode Go discovery case.

## P7-04 — Manual simulated trading

The restored Python fixtures verify pending orders across close events, a buy and sell round trip, exact balances and realized P&L, a rejected sell without inventory, and cancellation at the end of the window. The native runtime test launches the managed Python interpreter. It checks submission before the first event, stale revisions, invalid quantities, a second pending order, submission while playing, settlement during playback, insufficient holdings, and a clean account after rewind.

A settlement sample sent 20,000 observed events to the Python command and checked a late buy at the next open. On this host the single run took about 0.36 seconds including interpreter startup.

In native Sway with a disposable profile, a buy of 12 BTC submitted after the first open stayed pending until the next open at 110 USDT. A sell of 1 BTC submitted after a close filled at the following open at the same timestamp for 120 USDT. The account then showed 8,800 USDT cash, 11 BTC and 10 USDT realized P&L. A sell of 99 BTC stayed pending through two closes and was rejected at the next open. A buy submitted after the last open was cancelled at completion. **Restart window** cleared market observations, chart and order history, and restored 10,000 USDT and zero BTC.

The locked Foundation gate passed 333 automated tests and native Sway smoke. Desktop-feature strict Clippy and the local Markdown link audit passed. The existing Vite warnings remained, and the offline gate skipped the live OpenCode Go discovery case.

## P7-05 — Strategy execution during replay

The Python checks covered a signal triggered only when its close was released, a fill at the next eligible open, cancellation when the scheduled open was missing, and a delayed close that generated no signal. A published structured graph used its pinned definition after a draft edit, rejected a different timeframe, bought two units at 120 and sold them at 95. The Rust replay test exercised the real Python settlement process, rejected manual submission in a strategy window and reset the account on rewind.

In native Sway, selecting the published threshold revision started with zero observed events and 10,000 USDT. Opening events did not trigger a decision. Event three released the first available close and displayed a pending buy for 2 BTC. Resuming playback released event four at the same simulation timestamp and filled the order at 120 USDT, leaving 9,760 USDT and 2 BTC. Restart cleared the decision, tape, chart and account while retaining the revision.

The locked Foundation gate passed 337 automated tests and native Sway smoke. Desktop-feature strict Clippy and the local Markdown link audit passed. The existing Vite warnings remained, and the offline gate skipped the live OpenCode Go discovery case.

## P7-06 — Event and signal stepping

The Python fixtures found consecutive buy and sell signals in a published graph and stopped before their eligible opens. A separate Buy and hold fixture stopped at the buy signal, kept its order pending, and reached the end when searched again. The Rust integration test used the managed Python process. It rejected signal stepping in manual mode and during playback, masked the same-timestamp open at the stopping position, settled the fill on the single-event step, and advanced to completion when no new signal remained.

In native Sway, **Next signal** moved a published strategy from zero to three observed events and showed a pending buy of 2 BTC. **Next event** revealed the fourth event at the same timestamp and filled the order at 120 USDT. A later **Next signal** advanced to all eight events and reported no further signals. Restart cleared that message, the observed events and the account while retaining the pinned revision.

The locked Foundation gate passed 339 automated tests and native Sway smoke. Desktop-feature strict Clippy and the local Markdown link audit passed. The existing Vite warnings remained, and the offline gate skipped the live OpenCode Go discovery case.

## P7-07 — Breakpoints and conditional pauses

Deterministic-clock tests covered event-number, market-open, available-close and strategy-signal breakpoints. The market-close test stopped before the following open at the same timestamp and rejected a query for the unreleased position. The strategy test stopped with a pending order, resumed into the fill, and completed without retriggering the previous signal.

In native Sway, **Next strategy signal** paused a published strategy at event three with a pending 2 BTC buy. The clock and order stayed unchanged across two captures. **Next event** then released the same-timestamp open at event four and filled the order at 120 USDT.

The locked Foundation gate passed 341 automated tests and native Sway smoke. Desktop-feature strict Clippy and the local Markdown link audit passed. The existing Vite warnings remained, and the offline gate skipped the live OpenCode Go discovery case.

## P7-08 — Replay position and order inspectors

The Python replay fixture checked zero cost basis, value and unrealized P&L before a fill, exact position values after a partial sale, and exact fill gross, reference price, fee and realized P&L. The Rust integration test checked the same fields after the native host decoded the settlement response.

In native Sway, the selected pending order showed its requested size and submission with no fill values. Stepping to the next open updated that same inspector to a 2 BTC fill at 120 USDT, a gross value of 240 USDT and a zero fee. Position details updated the mark from the released close to the open, and displayed 240 USDT of cost basis and market value. Restart cleared the order inspector and reset the position values.

The locked Foundation gate passed 341 automated tests and native Sway smoke. Desktop-feature strict Clippy and the local Markdown link audit passed. The existing Vite warnings remained, and the offline gate skipped the live OpenCode Go discovery case.

## P7-09 — Saved replay sessions

The Rust integration test saved a named checkpoint with a pending manual order, closed and reopened the private catalog, and restored the observed cursor in a fresh replay runtime. It rejected a forward candle query and a save while playing, then reproduced the fill at the next eligible open. A mismatched pinned dataset was rejected while the active window stayed available.

In native Sway, a published strategy checkpoint was saved while paused at event three with a pending buy. A fresh Quanta process listed the saved session and reopened the same revision and three-event cursor. The buy was still pending and the chart had only one released candle. **Next event** released the fourth event and filled 2 BTC at 120 USDT.

The locked Foundation gate passed 342 automated tests and native Sway smoke. Desktop-feature strict Clippy and the local Markdown link audit passed. The existing Vite warnings remained, and the offline gate skipped the live OpenCode Go discovery case.

## P7-10 — Replay branching

The Rust test forked a saved manual checkpoint, reopened the branch and placed and filled a new buy. Saving the branch result recorded the branch as its parent. The original reopened at the same observation count with zero holdings and an empty order ledger. A request to branch from a missing source was rejected.

In native Sway, a manual checkpoint at event one was branched and reopened. The branch bought 1 BTC at 110 USDT on event two, and its saved result showed both parent links in the session picker. Reopening the original restored event one, 10,000 USDT, zero BTC and no order.

The locked Foundation gate passed 343 automated tests and native Sway smoke. Desktop-feature strict Clippy and the local Markdown link audit passed. The existing Vite warnings remained, and the offline gate skipped the live OpenCode Go discovery case.

## P7-11 — Manual versus automated comparisons

The Rust integration fixture reconstructed a matched pair through the same third event and verified the strategy fill and distinct cash values. It rejected a pair with different observed positions and rejected reversed trading modes. Comparing did not modify the active replay state.

In native Sway, two saved checkpoints compared at event four. The manual account displayed 1 BTC and 9,890 USDT cash. Buy and hold displayed 83.33333 BTC and 0.0004 USDT cash. The comparison used both saved inputs without opening either one into the active replay window.

The locked Foundation gate passed 344 automated tests and native Sway smoke. Desktop-feature strict Clippy and the local Markdown link audit passed. The existing Vite warnings remained, and the offline gate skipped the live OpenCode Go discovery case.

## P7-12 — Configurable synthetic market generation

The generator test published the same scenario twice and verified the same dataset identity. Changing the seed produced a distinct version. The stored Parquet candles were positive, contiguous and became available at close. Historical Replay loaded the expected event count. A separate test ran Buy and hold on synthetic candles, checked the result label and verified that the exported report preserved the seed and original settings.

In native Sway, adjusting the candle count generated a verified 241-candle dataset. Market Explorer plotted the candles and labeled the chart Synthetic data. Historical Replay was already open and picked up the new dataset without reopening the tab. Starting it displayed the synthetic label and revealed its first opening price on step.

The locked Foundation gate passed 346 automated tests and native Sway smoke. A final frontend build and native walkthrough covered the dataset-picker refresh. Desktop-feature strict Clippy and the local Markdown link audit passed. The existing Vite warnings remained, and the offline gate skipped the live OpenCode Go discovery case.

## P7-13 — Scenario templates

The generator tests checked the template registry, publication with edited template values, rejection of an unknown template, and distinct provenance for otherwise identical custom and templated settings. A completed run's report retained the template ID and version as well as the actual parameters.

In native Sway, the template picker listed three presets. Selecting Volatile decline populated its seed, trend and volatility. Increasing the candle count to 241 generated a labeled dataset whose saved manifest recorded the Volatile decline template at version 1 and the 241-candle override.

The locked Foundation gate passed 347 automated tests and native Sway smoke. Desktop-feature strict Clippy and the local Markdown link audit passed. The existing Vite warnings remained, and the offline gate skipped the live OpenCode Go discovery case.

## P7-14 — Compound market regimes

The generator fixture chained rising and falling regimes over a two-minute gap. It verified four exact close prices, the inherited opening price at the second regime, missing timestamps, the final timestamp and repeated dataset identity. A contradictory total was rejected. Regenerating a previously verified single-regime scenario still produced its original dataset ID.

In native Sway, the compound editor generated two 120-candle regimes with two missing minutes before the second. Reading the verified Parquet confirmed 240 candles, the exact 120,000 ms gap, and that the second regime opened at the previous closing price.

The locked Foundation gate passed 348 automated tests and native Sway smoke. Desktop-feature strict Clippy and the local Markdown link audit passed. The existing Vite warnings remained, and the offline gate skipped the live OpenCode Go discovery case.

## P7-15 — Deterministic scenario seeds

A fresh isolated Python process regenerated a published seeded template to the exact original dataset ID. The source catalog still had one record, and altering the recorded seed caused verification to reject the pinned identity.

In native Sway, Market Explorer generated a 240-candle scenario with seed 7. **Verify scenario seed** reported that generator version 1 reproduced the opened dataset ID. A read-only count confirmed that the private catalog held exactly the original BTC fixture and the generated dataset.

The locked Foundation gate passed 349 automated tests and native Sway smoke. Desktop-feature strict Clippy and the local Markdown link audit passed. The existing Vite warnings remained, and the offline gate skipped the live OpenCode Go discovery case.

## P7-16 — Expanded indicator playground

The chart fixture verified both fixed-point Bollinger bands for a known window, the input availability timestamp, unchanged values on an overlapping page, warm-up after a gap and a flat-price window. Strategy Studio and the chart now share the same band formula.

In native Sway, Market Explorer rendered the upper and lower 20-close bands on a generated 240-candle scenario. At the same 02:26 UTC candle, the chart showed the upper band at 105.36141254 and the lower band at 99.89558746, both available at 02:27 UTC.

The locked Foundation gate passed 350 automated tests and native Sway smoke. Desktop-feature strict Clippy and the local Markdown link audit passed. The existing Vite warnings remained, and the offline gate skipped the live OpenCode Go discovery case.

## P7-17 — Simultaneous indicator comparisons

The chart fixture compared a two-close primary against a four-close secondary on the same paged candles. Each value matched its standalone calculation, including the secondary's longer warm-up. An out-of-range secondary period was rejected. Chart preset tests verified comparison round-trips and legacy presets.

In native Sway, Market Explorer showed a solid 20-close simple moving average and a dashed 50-close minimum on the same 240-candle synthetic chart. At 00:31 UTC, the first line had a value while the second was still warming up. At 02:26 UTC, the shared crosshair showed 102.6285 and 100.22, both available at 02:27 UTC.

The locked Foundation gate passed 351 automated tests and native Sway smoke. Desktop-feature strict Clippy and the local Markdown link audit passed. The existing Vite warnings remained, and the offline gate skipped the live OpenCode Go discovery case.

## P7-18 — Component behaviour visualisations

The trace fixture preserved boolean false and numeric zero, kept available inputs visible while the output warmed up, and split line segments across unavailable points and non-consecutive candles.

In native Sway, Strategy Studio previewed the entry component on a 26-candle fixture with one late observation and a two-minute data gap. The output and both input tracks aligned on the same observations. Clicking an input track moved all three cursors together and updated the selected availability timestamp. The output rendered a separate late marker and restarted warm-up after the gap.

The locked Foundation gate passed 352 automated tests and native Sway smoke. Desktop-feature strict Clippy and the local Markdown link audit passed. The existing Vite warnings remained, and the offline gate skipped the live OpenCode Go discovery case.

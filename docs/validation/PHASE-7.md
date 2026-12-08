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

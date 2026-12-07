# Phase 7 verification

## P7-01 — Interactive historical replay runtime

A pinned minute fixture verified that a late candle closed after a newer candle became available, while closes at the same timestamp preceded the next open. The open payload contained only its price and time. Limit and start tests verified window boundaries. Native runtime tests verified that a new window revealed no events, that it exposed only the currently advanced event, that restart cleared the cursor, and that a late response could not replace a newer session.

The native Sway run opened the four-candle fixture with zero of eight events displayed. A single step showed only the first opening price. At the fifth event, the first candle closed at 00:03 UTC after the second candle closed at 00:02 UTC. Restart returned to zero events and cleared the table.

An initial locked gate exposed an intermittent profile lock on immediate queue reopen. Shutdown now explicitly releases the advisory lock after the worker and planner teardown. The saved-template reopen test passed in the rerun.

The completed locked Foundation gate passed 326 automated tests and the native Sway smoke check. Desktop-feature strict Clippy and the local Markdown link audit passed. The offline suite intentionally skips the live OpenCode Go discovery test. Vite reported its existing bundle-size and module-directive warnings.

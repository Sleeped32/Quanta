# Analytics Studio validation

The phase begins at P5-01. See the [research results contract](../RESEARCH-ENGINE.md), [task tracker](../../TASKS.md#phase-5--analytics-studio) and [roadmap](../ROADMAP.md).

## P5-01 — Metric calculation registry

The reference worker calculated all five existing result metrics through registry version 1 and persisted the version with the result. Reopening the verified result returned matching definitions. For an independent ledger with starting equity 10, final equity 11.5, four fills and fees of 0.08, the calculations preserved exact return 3/20 and drawdown 1/5. Zero starting equity kept the relative metrics unavailable.

The locked native Foundation gate with isolation tests enabled passed 225 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

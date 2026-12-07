# Quanta research engine

## Data contract

Normalised candles identify provider, venue, instrument, timeframe, UTC open/close, OHLCV, completeness and source snapshot. Instrument metadata declares quote/base currencies, tick and quantity rules and later contract details. Order observations deterministically. Reject invalid values and conflicting duplicates or retain them as explicitly quarantined inputs. Store quality facts including gaps, missing observations, duplicates, provenance, coverage and acquisition parameters. Resampling declares UTC bucket alignment and completeness rules. It preserves source gaps and excludes incomplete bars from the completed history.

Maintain immutable dataset versions and fingerprints over a defined canonical representation. Record raw source metadata and adapter/schema versions. An incremental update publishes a new manifest and preserves older experiment references. A reproducible synthetic dataset also records its generator/version, seed and scenario parameters.

## Simulation loop

For each event, advance the chronological clock, reveal eligible observations, process eligible fills, update the ledger, evaluate strategy/risk where scheduled, and record valuation and traces. Specify the exact precedence for same-time event types and a stable secondary order for instruments, strategies and order IDs. Each component reads a bounded history as of the simulation clock, including the close availability of higher-timeframe bars. Warm-up affects signal eligibility and is recorded in the manifest.

Use the event-driven engine as the verification reference. P0 and the initial P3 path start from spot, long-only and market orders. A proposed baseline for close-driven evaluation is a signal on the completed bar followed by a market fill at the next eligible bar open, with configured slippage, fees and precision. Treat the final interval, gaps, locked balances and missing quotes explicitly. Proposed default end-of-data policy leaves open positions marked to market and reports them separately. Any forced close must be configured and documented.

Order states represent submission, acceptance/rejection, fills and terminal outcomes. Introduce amendments, partial fills, limit and stop orders only with defined eligibility and deterministic ordering. For OHLC bars with an ambiguous stop and target, report ambiguity and use only the configured, supported policy. Examples include conservative precedence or rejecting the run for an ambiguous interval. Document whether mark, bid/ask or last price is used. Additional models for liquidity, latency, funding, margin and liquidation declare data requirements and fail clearly when those requirements are unmet.

## Accounting and analytics

Represent balances, reservations, quantities, costs and marks with declared precision and rounding. Book each fill once. Apply rounding and fee currency consistently and expose realised/unrealised P&L, net equity, orders, positions, trade and cost attribution. In the simple single-quote spot case, equity reconciles to quote cash plus marked base inventory. Cash and available holdings must respect the declared account constraints. Portfolio simulations route simultaneous orders through a joint ledger where capital is shared. Independent batch results retain their separate starting balances.

Results use a versioned common contract across compatible engines. Expose period, clock, units, baselines, valuation, input identities and defined tolerances. Register metric definitions with key/name, formula, units, sampling and annualisation rules, benchmark conventions and reasons for undefined results. Keep cost/decision traces linked by IDs. Publish provenance alongside aggregate charts and exports.

## Fast mode and experiment lifecycle

A fast engine uses the same compatible typed strategies, component semantics and accounting contract. Determine eligibility before execution. Explicitly reject unsupported custom code, stateful behavior, order types or execution assumptions unless parity is verified. Compare decisions, fill price/quantity/timing, ledger and reported equity against event-driven fixtures under identical configuration and documented tolerances. Benchmark only after equivalence.

An experiment records strategy and component revisions, dataset and instrument versions, time boundaries, engine/build identity, schema versions, parameters, costs, risk, seed, resource/settings context and artifact checksums. Use an immutable input manifest and a status history. Retain failure diagnostics and completed trials. An interrupted job can resume from a compatible checkpoint, or create a new run when input or runtime identity differs.

Use chronological train/validation/test separation and report walk-forward windows and any overlap or gaps. Keep held-out windows out of candidate selection. Disclose objective, trial budget, seed, time and dataset reuse, and how uncertainty is measured. Support constraint-aware grid/random/Optuna search, multi-objective comparisons, parameter sensitivity, ablation and cost stress. Choose dependence-aware resampling for time series where appropriate and label its assumptions. See [tests](TESTING.md) for reference fixtures.

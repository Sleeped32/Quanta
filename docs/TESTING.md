# Quanta testing

Keep standard automated checks deterministic and runnable without network access. Separate opt-in live market and provider tests, installed desktop checks on Arch/Sway, and performance measurements. Record what ran, test inputs, environment, exit status and evidence. Carry failed cases and known limitations forward.

Use the [locked production setup](../README.md#production-dependency-setup) and the [Quanta Lab build and test commands](../HANDOFF.md#build-and-test) to verify each workspace against its own lockfiles. Record Phase 1 results in [Phase 1 validation](validation/PHASE-1.md).

Run the [cross-language contract checks](../README.md#shared-contract-checks) after edits to a shared payload. Update the schema and fixture set together and cover decoding, invalid payloads and round-trip output.

| Layer | Coverage |
|---|---|
| Unit and domain | UTC availability, gap handling and resampling, component calculations and warm-up, order states, ledger arithmetic, precision, metric edge cases and schema validation |
| Independent financial reference | Hand calculations or independent implementation for fills, fees, balance, equity and later allocation, funding and liquidation |
| Contract | React/Rust/Python payloads, version negotiation, progress, cancellation, timeouts, malformed messages, artifact ownership and typed provider messages |
| Integration | Data ingest through run and reopen, SQLite migrations, publisher interruption, worker crash/restart, provider streams, stale models and backup restore |
| Parity | Compatible strategies in fast and event-driven engines with same inputs and explicit tolerances, plus unsupported-capability rejection |
| Interface | Docking, restored state, keyboard, narrow tile, scaling, clipboard/dialogs, offline and error recovery, replay masks and cross-panel evidence |
| Security | Resource limits, path handling, custom-code approval, scoped AI context, redaction and safe imported content |
| Performance | Cold start, UI latency, charts, worker queue, cancellation and memory on actual target hardware |

## Foundation regression gate

Run from a Quanta checkout with the pinned toolchains and warm caches.

```sh
./scripts/check-foundation.sh
./scripts/check-foundation.sh --native
```

The default run installs the frozen production dependencies offline and checks the TypeScript contract and desktop tests, Python framing tests, Rust formatting, strict Clippy, catalog migrations, worker jobs, and mentor transport and history. With empty caches, perform the [locked dependency setup](../README.md#production-dependency-setup) with network access first. The default suite excludes the opt-in public model catalog check.

The native run adds the embedded desktop build and a disposable headless Sway profile. Install Sway, wtype, grim, jq, and the SQLite CLI for this run. It drives the production keyboard path, verifies a Python job and SQLite integrity, and checks Review and Results restoration and GLM-5.3 conversation continuity across two native processes. It uses a numeric loopback provider and a synthetic key. The command prints the temporary evidence directory containing the native logs, screenshots and request metadata. [Milestone evidence](validation/PHASE-1.md#phase-1-exit-gate)

## Production catalog checks

Run `cargo +stable test --locked --offline --manifest-path apps/desktop/src-tauri/Cargo.toml --test catalog` to create a fresh schema, migrate from v1, force a rollback and restore a verified SQLite backup into a separate disposable profile. The desktop stores the catalog under its app-local data directory in `private/catalog.sqlite3`. Diagnostics reports the current schema or a safe recovery message. [Catalog validation](validation/PHASE-1.md#p1-13--sqlite-catalog-and-migrations)

## Independent reference cases

Use small auditable fixtures and precise assertions that cover the following.

- No trades preserves balances. A constant price with fees yields a loss equal to applicable costs. Rising and falling prices reconcile realised outcomes and remaining cash.
- A full-capital trade with fees charged in quote currency starts at 1,000, buys at 100, sells at 120 and pays 0.1% at each fill. Before any exchange rounding or slippage, quantity is `1,000 / (100 × 1.001)` and ending quote is `quantity × 120 × 0.999 ≈ 1,197.6023976`. Check quantity, both fees and the ledger as well as the final amount.
- Invalid quantity and insufficient cash reject cleanly. The same event identifier cannot fill twice. Test mark-to-market for open positions and any separately supported forced-close configuration.
- A close signal cannot fill at an already consumed price under the next-open policy. A strategy cannot view future bars, including later higher-timeframe closes. Alter a future-only suffix and verify preceding decisions and fills are unchanged.
- Deliberate data gaps and ambiguous same-candle stop/target triggers follow the declared policy. Verify cost model, rounding, calendar and period boundaries, event ordering and repeatability.
- Test empty performance series, zero volatility, missing returns, and undefined ratios. Metric output includes explicit unavailable reasons. Match benchmarks to the intended period and assumptions.

The P0-11 hand-calculated expectations, runnable rising-price scenario and rational-arithmetic tests live in [tests/reference](../tests/reference). The prototype compares integer amounts exactly. [Reference policy and test commands](RESEARCH-ENGINE.md#p0-11-reference-spot-policy)

Set decimal rounding and parity tolerance per documented contract. Track fixture provenance and check independent computations before treating a golden result as authoritative. Capture return codes and artifact hashes for reproducibility. See the [Phase 0 validation plan](validation/PLAN.md) for evidence requirements.

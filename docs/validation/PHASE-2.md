# Phase 2 validation

Market Explorer delivers the v0.2 Market workstation. Record commands, inputs, results and observed limits here by [task ID](../../TASKS.md#phase-2--market-explorer).

## Foundation baseline

**7 December 2026 · baseline `fb8a2fc`.** The primary checkout on local `master` and the linked Phase 0 worktree were clean. GitHub `refs/heads/main` matched `fb8a2fc0fe8d2450b6e5e5b3e8d22cca8a24fd93` before the kickoff edits.

| Command | Observed result |
|---|---|
| `./scripts/check-foundation.sh --native` | Exited 0. Frozen offline installs, type checks, frontend build, Rust formatting and strict Clippy passed. All 63 automated cases passed (27 TypeScript contract, 15 desktop, 3 Python and 18 Rust). The opt-in public model discovery test was ignored. Vite still warned about the 666.14 kB JavaScript chunk. |
| Native stage of the same gate | The locked native build passed. Two desktop processes used a disposable headless Sway profile and loopback provider. Review and Results restored, the Python job returned 85,344, three GLM-5.3 loopback turns completed with one routing ID, and SQLite integrity was `ok`. |
| `cargo +stable clippy --manifest-path apps/desktop/src-tauri/Cargo.toml --locked --offline --features desktop --all-targets -- -D warnings` | Exited 0. |

The run covered the current production checkout. The prior [clean-export check](PHASE-1.md#p1-20--integration-and-regression-checks) and [authenticated Go check](PHASE-1.md#authenticated-trading-mentor-check) remain separate Phase 1 evidence. Quanta Lab's [public market-data and network-isolated reopen checks](RESULTS.md#p0-10--historical-data-acquisition) are the Phase 0 reference for later production verification.

## P2-01 — Instrument and market data contract

**Ready.** The [kickoff plan](../superpowers/plans/2026-12-07-market-data-contract.md) defines the expected fixtures and commands. Record the baseline, structural schema results, the accept/reject and canonical round-trip results in each language, and the Foundation regression when implementation lands.

## Phase 2 exit gate

**Pending.** Close v0.2 against [Q-02 and Q-03](../SPECIFICATION.md#functional-requirements) and the [roadmap](../ROADMAP.md).

| Criterion | Evidence to collect |
|---|---|
| Public acquisition and local import | Download a real public historical spot dataset and import representative CSV and Parquet files through the production workflow. Capture source provenance and independent checks of representative UTC times, exact OHLCV and row counts. Cover cancellation, retry and exhaustion with repeatable fixtures. |
| Data quality and immutable history | Verify duplicate, gap, invalid row and incomplete candle handling. An incremental extension retains the earlier snapshot and publishes a new fingerprint. Reopen both versions offline and check their IDs, stored contents and quality reports. Verify failed and cancelled writes preserve the previous version. |
| Interactive exploration | On target Sway, open the offline dataset in the production library. Check bounded financial chart navigation, crosshair, volume, indicator overlays, the quality inspector and a saved chart configuration across restart. Compare a basic indicator with independent fixture values. |
| Foundation regression | Rerun the locked offline and native Foundation gate. Record the production Market Explorer test inputs, platform and any unreproduced cases. |

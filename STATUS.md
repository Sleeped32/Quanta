# Quanta status

**7 December 2026.** P2-06 passed. Binance history reads recover from transient failures and share rate-limit cooldowns within the research process. [Evidence](docs/validation/PHASE-2.md#p2-06--binance-rate-limits-and-retries)

| Field | Current value |
|---|---|
| Active phase | Phase 2 — Market Explorer (v0.2 Market workstation). v0.1 Foundation is complete. |
| Next task | P2-07 sequence quality validation is ready. [Phase 2 tracker](TASKS.md#phase-2--market-explorer) |
| Latest verification | Four offline retry tests covered recovery, exhaustion, cooldown expiry and terminal HTTP errors. A live BTCUSDT candle matched the P2-03 reference. [Evidence](docs/validation/PHASE-2.md#p2-06--binance-rate-limits-and-retries) |
| Architecture | Validated Dockview, native Inspector, bounded charts, React Flow, Monaco and canvas. The Python lifecycle, IPC, bounded workers and SQLite/Parquet/DuckDB probes passed. Historical Preview reads Parquet through DuckDB. The reference simulator and bounded batch evaluator emit matching strategy, order, fill and equity traces on eligible data. |
| Git | Commit verified work locally and push it to `origin/main` at `git@github.com:Sleeped32/Quanta.git`. |
| Runtime AI | Trading Mentor uses OpenCode Go with GLM-5.3. Authenticated model discovery, live streaming and conversation recall after native restart passed. [Live evidence](docs/validation/PHASE-1.md#authenticated-trading-mentor-check) |
| Development workflow | Codex executes directly. P0-14 remains paused with partial evidence and is outside the Phase 0 exit gate. See [D-31](docs/DECISIONS.md). |
| Phase 0 baseline | `0986925`. The closeout recheck and the original evidence are recorded in [validation results](docs/validation/RESULTS.md#phase-0-closeout). |
| Known evidence gap | The accessible concept chat cuts off several long drafts. Reconstructed details are recorded in the decision log. |

Update this page after each checkpoint with the date, current task, local commit if any, confirmed commands and results, blockers, and the next actionable task. Record new evidence in [Phase 2 validation](docs/validation/PHASE-2.md). The [Phase 1 exit gate](docs/validation/PHASE-1.md#phase-1-exit-gate), [Phase 0 results](docs/validation/RESULTS.md) and [prototype benchmarks](docs/validation/BENCHMARKS.md) preserve earlier evidence.

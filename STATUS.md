# Quanta status

**7 December 2026.** P0-01 through P0-12 are verified. The batch strategy prototype matched the reference engine exactly on the pinned market data and synthetic traces through 100,000 candles. [Validation evidence](docs/validation/RESULTS.md#p0-12--strategy-contract-and-fast-engine-feasibility)

| Field | Current value |
|---|---|
| Active phase | Phase 0 — Architecture validation |
| Next task | P0-13 is ready for local checks. Live OpenCode Go verification requires configured provider access. |
| Architecture | Validated Dockview, native Inspector, bounded charts, React Flow, Monaco and canvas. The Python lifecycle, IPC, bounded workers and SQLite/Parquet/DuckDB probes passed. Historical Preview reads Parquet through DuckDB. The reference simulator and bounded batch evaluator emit matching strategy, order, fill and equity traces on eligible data. |
| Git | Commit verified work locally and push it to `origin/main` at `git@github.com:Sleeped32/Quanta.git`. |
| Runtime AI | Optional OpenCode Go API integration is pending under P0-13. Live checks require user-configured access. |
| Development workflow | Codex executes directly. No OpenCode agent delegation. P0-14 is blocked under the current workflow, with existing smoke evidence preserved. |
| Phase 1 | Gate remains closed. See the [remaining investigations and exit criteria](docs/validation/PLAN.md#phase-0-exit-gate). |
| Known evidence gap | The accessible concept chat cuts off several long drafts. Reconstructed details are recorded in the decision log. |

Update this page after each checkpoint with the date, current task, local commit if any, confirmed commands and results, blockers, and the next actionable task. Put measurements in [Phase 0 results](docs/validation/RESULTS.md) and [benchmarks](docs/validation/BENCHMARKS.md).

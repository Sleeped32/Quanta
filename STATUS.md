# Quanta status

**7 December 2026.** P1-07 passed. Research and Review workspaces retain each workspace's open documents and selection using stable IDs. [Navigation evidence](docs/validation/PHASE-1.md#p1-07--workspace-and-document-navigation)

| Field | Current value |
|---|---|
| Active phase | Phase 1 — Application foundation |
| Next task | P1-08 is ready. Integrate dockable panels and restore saved layouts. [Phase 1 tracker](TASKS.md#phase-1--application-foundation) |
| Latest verification | Four navigation tests passed. Browser checks covered document opening and closing, tab keys and focus, workspace isolation, stable IDs, reload and corrupt-state recovery. |
| Architecture | Validated Dockview, native Inspector, bounded charts, React Flow, Monaco and canvas. The Python lifecycle, IPC, bounded workers and SQLite/Parquet/DuckDB probes passed. Historical Preview reads Parquet through DuckDB. The reference simulator and bounded batch evaluator emit matching strategy, order, fill and equity traces on eligible data. |
| Git | Commit verified work locally and push it to `origin/main` at `git@github.com:Sleeped32/Quanta.git`. |
| Runtime AI | Diagnostics provides the optional Go conversation adapter. Public and authenticated discovery, native live text and context, and local mock cases passed. The live test used an owner-only temporary key file. |
| Development workflow | Codex executes directly. P0-14 remains paused with partial evidence and is outside the Phase 0 exit gate. See [D-31](docs/DECISIONS.md). |
| Phase 0 baseline | `0986925`. The closeout recheck and the original evidence are recorded in [validation results](docs/validation/RESULTS.md#phase-0-closeout). |
| Known evidence gap | The accessible concept chat cuts off several long drafts. Reconstructed details are recorded in the decision log. |

Update this page after each checkpoint with the date, current task, local commit if any, confirmed commands and results, blockers, and the next actionable task. Record new evidence in [Phase 1 validation](docs/validation/PHASE-1.md). The [Phase 0 results](docs/validation/RESULTS.md) and [benchmarks](docs/validation/BENCHMARKS.md) preserve the prototype baseline.

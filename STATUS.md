# Quanta status

**7 December 2026.** P1-05 and P1-06 passed. The desktop package exports Nord Research controls and the production Tauri window embeds the React shell. [Component evidence](docs/validation/PHASE-1.md#p1-05--shared-ui-components) · [Shell evidence](docs/validation/PHASE-1.md#p1-06--desktop-shell)

| Field | Current value |
|---|---|
| Active phase | Phase 1 — Application foundation |
| Next task | P1-07 is ready. Implement workspace and document navigation. [Phase 1 tracker](TASKS.md#phase-1--application-foundation) |
| Latest verification | The production binary loaded the workspace on Wayland under headless Sway, rendered at 900 px and 380 px, and exited cleanly. The WebKitGTK checks covered keyboard focus and About disclosure. |
| Architecture | Validated Dockview, native Inspector, bounded charts, React Flow, Monaco and canvas. The Python lifecycle, IPC, bounded workers and SQLite/Parquet/DuckDB probes passed. Historical Preview reads Parquet through DuckDB. The reference simulator and bounded batch evaluator emit matching strategy, order, fill and equity traces on eligible data. |
| Git | Commit verified work locally and push it to `origin/main` at `git@github.com:Sleeped32/Quanta.git`. |
| Runtime AI | Diagnostics provides the optional Go conversation adapter. Public and authenticated discovery, native live text and context, and local mock cases passed. The live test used an owner-only temporary key file. |
| Development workflow | Codex executes directly. P0-14 remains paused with partial evidence and is outside the Phase 0 exit gate. See [D-31](docs/DECISIONS.md). |
| Phase 0 baseline | `0986925`. The closeout recheck and the original evidence are recorded in [validation results](docs/validation/RESULTS.md#phase-0-closeout). |
| Known evidence gap | The accessible concept chat cuts off several long drafts. Reconstructed details are recorded in the decision log. |

Update this page after each checkpoint with the date, current task, local commit if any, confirmed commands and results, blockers, and the next actionable task. Record new evidence in [Phase 1 validation](docs/validation/PHASE-1.md). The [Phase 0 results](docs/validation/RESULTS.md) and [benchmarks](docs/validation/BENCHMARKS.md) preserve the prototype baseline.

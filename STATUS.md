# Quanta status

**7 December 2026.** P0-01 through P0-05 are verified. The P0-05 checkpoint adds the strategy graph, research canvas and Python scratchpad to Quanta Lab. On Sway 1.12, it exercised 3- and 400-node graphs, linked source selection, interactive research cards, Monaco’s bundled worker and Neovim save events. [Editor evidence](docs/validation/RESULTS.md#p0-05--visual-editors-and-canvas) · [Graph measurements](docs/validation/BENCHMARKS.md#p0-05--strategy-graph-scale-on-sway)

| Field | Current value |
|---|---|
| Active phase | Phase 0 — Architecture validation |
| Next task | P0-06 is ready. Verify the Python runtime lifecycle and document the delivery path. |
| Architecture | Validated Dockview layout restoration and one native Inspector. Lightweight Charts and ECharts share a bounded window and linked cursor. React Flow, Monaco and the reference-based research canvas passed the prototype checks. Research runtime and storage-backed chart reads remain investigations. |
| Git | Commit verified work locally and push it to `origin/main` at `git@github.com:Sleeped32/Quanta.git`. |
| Runtime AI | Optional OpenCode Go API integration is pending under P0-13. Live checks require user-configured access. |
| Development workflow | Codex executes directly. No OpenCode agent delegation. P0-14 is blocked under the current workflow, with existing smoke evidence preserved. |
| Phase 1 | Gate remains closed. See the [remaining investigations and exit criteria](docs/validation/PLAN.md#phase-0-exit-gate). |
| Known evidence gap | The accessible concept chat cuts off several long drafts. Reconstructed details are recorded in the decision log. |

Update this page after each checkpoint with the date, current task, local commit if any, confirmed commands and results, blockers, and the next actionable task. Put measurements in [Phase 0 results](docs/validation/RESULTS.md) and [benchmarks](docs/validation/BENCHMARKS.md).

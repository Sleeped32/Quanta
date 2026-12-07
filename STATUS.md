# Quanta status

**7 December 2026.** P0-01 through P0-06 are verified. Quanta Lab launched the pinned Python coordinator probe, diagnosed missing runtime components, restarted after a crash, and reaped its child on native app exit. The relocated runtime prefix worked on Arch/Sway without uv on the executable search path. [Runtime evidence](docs/validation/RESULTS.md#p0-06--python-runtime-lifecycle) · [Delivery path](docs/PYTHON-RUNTIME.md)

| Field | Current value |
|---|---|
| Active phase | Phase 0 — Architecture validation |
| Next task | P0-07 is ready. Compare framed subprocess streams with a private Unix socket. |
| Architecture | Validated Dockview layout restoration and one native Inspector. Lightweight Charts and ECharts share a bounded window and linked cursor. React Flow, Monaco and the reference-based research canvas passed the prototype checks. The Python lifecycle probe passed. Typed local IPC and storage-backed chart reads remain investigations. |
| Git | Commit verified work locally and push it to `origin/main` at `git@github.com:Sleeped32/Quanta.git`. |
| Runtime AI | Optional OpenCode Go API integration is pending under P0-13. Live checks require user-configured access. |
| Development workflow | Codex executes directly. No OpenCode agent delegation. P0-14 is blocked under the current workflow, with existing smoke evidence preserved. |
| Phase 1 | Gate remains closed. See the [remaining investigations and exit criteria](docs/validation/PLAN.md#phase-0-exit-gate). |
| Known evidence gap | The accessible concept chat cuts off several long drafts. Reconstructed details are recorded in the decision log. |

Update this page after each checkpoint with the date, current task, local commit if any, confirmed commands and results, blockers, and the next actionable task. Put measurements in [Phase 0 results](docs/validation/RESULTS.md) and [benchmarks](docs/validation/BENCHMARKS.md).

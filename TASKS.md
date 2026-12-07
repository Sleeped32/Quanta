# Quanta tasks

All tasks are pending at the documentation baseline. Use [the validation plan](docs/validation/PLAN.md) for pass criteria. Keep the backlog IDs stable so evidence and handoffs can reference them.

| ID | Phase 0 task | Depends on | State |
|---|---|---|---|
| P0-01 | Inspect Arch Linux toolchain and verify a minimal launch | Workspace and local Git setup | Ready |
| P0-02 | Validate Tauri shell and Wayland/Sway interactions | P0-01 | Pending |
| P0-03 | Validate docking, layout restoration and detached windows | P0-02 | Pending |
| P0-04 | Validate financial and analytical charts | P0-02 | Pending |
| P0-05 | Validate graph, code and canvas editors | P0-02 | Pending |
| P0-06 | Validate Python lifecycle | P0-01 | Pending |
| P0-07 | Validate typed local IPC and artifact transfer | P0-02, P0-06 | Pending |
| P0-08 | Validate workers, scheduling, cancellation and recovery | P0-06, P0-07 | Pending |
| P0-09 | Validate SQLite, Parquet, DuckDB and reproducibility | P0-06 | Pending |
| P0-10 | Acquire, verify and render public historical data | P0-04, P0-09 | Pending |
| P0-11 | Validate reference simulation and accounting | P0-06, P0-09 | Pending |
| P0-12 | Validate strategy contracts and fast-engine feasibility | P0-11 | Pending |
| P0-13 | Validate OpenCode Go runtime integration | P0-02, P0-07, user-configured provider access for live cases | Pending |
| P0-14 | Validate Codex-to-OpenCode delegation | P0-01, user-configured OpenCode | Pending |

## First working session

- [ ] Inspect the workspace and initialise local Git when the root is confirmed. Record the repository path and remote check without printing unrelated machine configuration.
- [ ] Capture the installed versions and missing prerequisites in the [environment report](docs/validation/ENVIRONMENT.md).
- [ ] Define the P0-01 build and launch check. Start Quanta Lab and record actual evidence or the exact blocker.
- [ ] Check OpenCode availability and run the P0-14 smoke task when ready. Continue independent validation if a provider dependency blocks one stream.
- [ ] Update this tracker, [status](STATUS.md) and [results](docs/validation/RESULTS.md).

Use `Ready`, `In progress`, `Blocked`, `Passed` or `Failed`. Link evidence beside any terminal state and include the next action for a blocked or failed check. The [roadmap](docs/ROADMAP.md) and [implementation backlog](docs/IMPLEMENTATION-BACKLOG.md) cover subsequent phases.

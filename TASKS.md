# Quanta tasks

Use the [validation plan](docs/validation/PLAN.md) for Phase 0 criteria and the [roadmap](docs/ROADMAP.md) and [implementation backlog](docs/IMPLEMENTATION-BACKLOG.md) for Phase 1. Keep IDs stable so evidence and handoffs can reference them.

## Phase 1 — Application foundation

| ID | Task | Depends on | State |
|---|---|---|---|
| P1-01 | Initialise the production monorepo | Phase 0 exit gate met | Passed. Verified production workspace discovery, Rust and Python entry points and Quanta Lab from a clean export. [Evidence](docs/validation/PHASE-1.md#p1-01--production-monorepo). |
| P1-02 | Configure dependency management and lockfiles | P1-01 | Ready. [Phase 1 backlog](docs/IMPLEMENTATION-BACKLOG.md#phase-1--application-foundation). |

## Phase 0 — Architecture validation

Closed on 7 December 2026. [Exit evidence](docs/validation/RESULTS.md#phase-0-closeout)

| ID | Phase 0 task | Depends on | State |
|---|---|---|---|
| P0-01 | Inspect Arch Linux toolchain and verify a minimal launch | Workspace and local Git setup | Passed. [Launch evidence](docs/validation/RESULTS.md#p0-01--development-environment). |
| P0-02 | Validate Tauri shell and Wayland/Sway interactions | P0-01 | Passed. [Interaction evidence](docs/validation/RESULTS.md#p0-02--tauri-and-wayland). |
| P0-03 | Validate docking, layout restoration and detached windows | P0-02 | Passed. [Docking and detached-window evidence](docs/validation/RESULTS.md#p0-03--dockable-workspace). |
| P0-04 | Validate financial and analytical charts | P0-02 | Passed for bounded rendering with 10k, 100k, 500k and 1M synthetic inputs on Sway. [Chart evidence](docs/validation/RESULTS.md#p0-04--financial-and-analytical-charts). |
| P0-05 | Validate graph, code and canvas editors | P0-02 | Passed on Sway for the prototype editors and linked cards. [Editor evidence](docs/validation/RESULTS.md#p0-05--visual-editors-and-canvas). |
| P0-06 | Validate Python lifecycle | P0-01 | Passed for the development and relocated runtime probe. [Lifecycle evidence](docs/validation/RESULTS.md#p0-06--python-runtime-lifecycle). |
| P0-07 | Validate typed local IPC and artifact transfer | P0-02, P0-06 | Passed on both transports. Framed subprocess streams selected. [IPC evidence](docs/validation/RESULTS.md#p0-07--local-communication). |
| P0-08 | Validate workers, scheduling, cancellation and recovery | P0-06, P0-07 | Passed for bounded synthetic jobs and persisted recovery. [Worker evidence](docs/validation/RESULTS.md#p0-08--workers-and-scheduling). |
| P0-09 | Validate SQLite, Parquet, DuckDB and reproducibility | P0-06 | Passed for the headless synthetic probe, up to 1M candles. [Storage evidence](docs/validation/RESULTS.md#p0-09--storage-and-reproducibility). |
| P0-10 | Acquire, verify and render public historical data | P0-04, P0-09 | Passed for two days of Binance BTC/USDT spot candles and native offline reopen. [Market data evidence](docs/validation/RESULTS.md#p0-10--historical-data-acquisition). |
| P0-11 | Validate reference simulation and accounting | P0-06, P0-09 | Passed for the headless BTC/USDT simulator, independent fixtures and offline catalog replay. [Reference evidence](docs/validation/RESULTS.md#p0-11--reference-engine). |
| P0-12 | Validate strategy contracts and fast-engine feasibility | P0-11 | Passed for the versioned strategy contract and bounded spot batch mode. [Parity and timings](docs/validation/RESULTS.md#p0-12--strategy-contract-and-fast-engine-feasibility). |
| P0-13 | Validate OpenCode Go runtime integration | P0-02, P0-07, user-configured provider access for live cases | Passed for native authenticated chat and streaming on Iceman Contributor Free, with public discovery and local mock cases verified. [Runtime evidence](docs/validation/RESULTS.md#p0-13--opencode-go-runtime-integration). |
| P0-14 | Validate Codex-to-OpenCode delegation | P0-01, user reauthorisation and configured OpenCode for new agent runs | Paused. Deferred from the Phase 0 exit gate by D-31. [Partial evidence and remaining cases](docs/validation/RESULTS.md#p0-14--development-delegation). |

## First working session record

- [x] Inspect the workspace and initialise local Git when the root is confirmed. Record the repository path and remote check without printing unrelated machine configuration.
- [x] Capture the installed versions and missing prerequisites in the [environment report](docs/validation/ENVIRONMENT.md).
- [x] Define the P0-01 build and launch check. Start Quanta Lab and record actual evidence or the exact blocker.
- [x] Capture the original P0-14 implementation and read-only review smoke runs. The remaining delegation cases are paused.
- [x] Update this tracker, [status](STATUS.md) and [results](docs/validation/RESULTS.md).

Use `Ready`, `In progress`, `Paused`, `Blocked`, `Passed` or `Failed`. Link evidence beside any terminal state and record the condition for resuming a paused or blocked task.

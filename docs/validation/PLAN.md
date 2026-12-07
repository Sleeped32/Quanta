# Quanta Phase 0 validation plan

**Goal** — Resolve the architectural choices that would be expensive to reverse and establish reproducible simulation correctness on the target machine.

**Approach** — Build a small integrated Quanta Lab under `prototypes/quanta-lab/`. It uses the proposed desktop, research, storage and provider boundaries. Keep independent financial fixtures under `tests/reference/`. Promote prototype code only after integration review and verification. The [task tracker](../../TASKS.md) is the live dependency map.

## P0-01 — Development environment

Record the actual Arch/Sway session, Rust/Cargo, Node/pnpm, Python/uv, Git, Tauri system dependencies, OpenCode availability, and build/launch commands. The initial check confirmed the project root and the then-required remote-free Git setup. See the [repository workflow](../../AGENTS.md) for current Git instructions. **Pass** when the minimal, repeatable Tauri build launches on the user's machine with prerequisites recorded. Record a headless-only run as partial evidence.

## P0-02 — Tauri and Wayland

Create the Tauri/Rust and React/TypeScript window and exercise focus, keyboard, pointer, resize, fullscreen, clipboard, file selection and scaling under Sway. **Pass** when those functions work reliably on the actual compositor, with workarounds and limitations recorded.

## P0-03 — Dockable workspace

Test Dockview drag and drop, resizing, tab groups, maximisation, layout serialisation and restart restoration. Try detached native windows and validate synchronization or document the in-window alternative. **Pass** when layouts survive restart and a supported detached-panel path is established or intentionally scoped down.

## P0-04 — Financial and analytical charts

Run Lightweight Charts and ECharts inside the target webview. Exercise candles, volume, overlays, markers, multiple panes, linked cursors, resize and bounded reading on 10k, 100k, 500k and 1M-observation inputs. Record input size and rendered count independently. **Pass** when representative datasets stay interactive and timing, memory and fallback policies are recorded.

## P0-05 — Visual editors and canvas

Test React Flow layouts, node wiring, graph serialisation and linked selections. Try interactive research canvas items, Monaco worker loading and Python editing, and an external editor with change events. Use simple and hundreds-of-nodes cases. **Pass** when the editors and linked content work acceptably in the target webview and the large-case costs are documented.

## P0-06 — Python runtime lifecycle

Compare managed uv during development with a packaged or otherwise controlled Linux distribution plan. Test normal launch, missing runtime/dependency, crash, restart and application exit. **Pass** when Quanta starts the core and closes or manages children reliably, with a documented delivery path and diagnosed failures.

## P0-07 — Local communication

Compare framed subprocess streams and a private Unix socket. Exercise requests, replies, errors, version negotiation, progress, cancellation, streaming and references to large data artifacts. Verify malformed and oversized frame handling and disconnection. **Pass** when contract tests pass and evidence supports a practical transport decision.

## P0-08 — Workers and scheduling

Run concurrent jobs, progress, worker crashes, cancellation, resource constraints and interrupted checkpoints. Test the final states and cleanup. **Pass** when single-worker failure or cancellation leaves the desktop responsive and persisted jobs/artifacts consistent.

## P0-09 — Storage and reproducibility

Wire SQLite, Parquet and DuckDB using representative and scaled datasets. Test migrations, fingerprints, atomic publication, concurrent reads and interruption during a write. Reopen the original inputs and results after restart. **Pass** when completed objects always refer to intact artifacts and a repeatable result can be reopened and checked by identity.

## P0-10 — Historical data acquisition

Select a public cryptocurrency adapter based on verified availability and coverage. Capture actual provenance. Exercise pagination, retries/rate limits, deduplication, gaps, UTC, incomplete candles, incremental ingestion and Parquet reopen. **Pass** when a real validated historical dataset renders in Quanta Lab and reopens offline. Record fixture and live outcomes independently.

## P0-11 — Reference engine

Build one spot instrument, long-only, market orders, explicit timing, configurable fees/slippage, cash and asset accounting, equity and deterministic decision traces. Run the independently computed fee, rising/falling, constant and no-trade cases. Cover rejected orders, duplicate event, missing observations, future-data access, end of data and the documented intrabar ambiguity rule. **Pass** when all supported [reference cases](../TESTING.md#independent-reference-cases) and accounting invariants reconcile with recorded assumptions. The intrabar case can validate an explicit rejection in the market-only prototype.

## P0-12 — Strategy contract and fast-engine feasibility

Validate structured conditions, fixed allocation, SMA, EMA, RSI and crossover components and a minimal Python extension contract. Test the same supported strategy and data through reference and minimal fast implementations. **Pass** when decisions, fills and equity agree within declared tolerances and unsupported semantics are identified upfront. Confirm a credible fast-engine boundary or record an evidence-backed fallback to event-driven execution.

## P0-13 — OpenCode Go runtime integration

Build a minimal conversation view with backend provider adapter. Test user-owned authentication, discoverable models, text streaming, context, cancellation, errors, optional reasoning settings and a harmless mock research tool or structured response. **Pass** when the app can complete a real conversation through the user's configured subscription and captures model-specific capability and failure results. Record absent credentials as blocked for live checks. Mock successes are useful evidence for the adapter.

## P0-14 — Development delegation

**Paused and deferred from the exit gate** by owner decision D-31. The original criteria covered CLI discovery, implementation and read-only review in disposable worktrees, real diff inspection and independent tests. They also covered interruption, failed delegated tests, unavailable configured access and isolated parallel ownership. A future pass still requires the remaining cases and evidence of failures and guardrails. The [partial results](RESULTS.md#p0-14--development-delegation) preserve the executed cases.

## Measurement targets

These are provisional engineering targets from the concept plan and await target-machine measurement.

| Metric | Provisional target |
|---|---|
| Cold desktop startup | < 5 s |
| Ordinary UI interaction | < 100 ms |
| Financial chart interaction | Aim for 60 FPS with no sustained freezes |
| Job progress delivery | ≤ 500 ms |
| Cooperative cancellation | ≤ 2 s |
| Workspace restoration | < 2 s |
| Idle application CPU | Approximately 1–2% or less, with sampling convention documented |
| Fault isolation | Worker failure does not crash the desktop |
| Reference and reproducibility tests | All applicable cases pass |

Record hardware, dependency versions, cold/warm setup, sample count, data and rendered sizes, workload, memory and observed variation in [benchmarks](BENCHMARKS.md). Establish memory and throughput thresholds after baseline measurements.

## Fallback decisions

Evaluate Electron if the target webview prevents stable core desktop operation, native windows or constrained layouts if Dockview popouts fail, chart extensions or alternate renderers when measured chart limits block core workflows, CodeMirror if Monaco is unsuitable, and a dedicated canvas if React Flow is unfit for richer research objects. Investigate alternative framed transport, Python packaging or narrow Numba/Rust acceleration when their measured blockers justify it. Scope event-driven execution to incompatible fast cases and keep provider-specific behavior behind adapters. Document evidence, cost and consequences before changing the baseline.

## Phase 0 exit gate

Require P0-01 through P0-13 within their documented acceptance scope. Confirm the working Arch/Sway prototype, viable docking, charts and editors, stable runtime and IPC, isolated workers and recovery, reopened originals through the storage stack, a live public market dataset, independently reconciled reference results, a documented fast-engine boundary and live in-app Go. Record environment, decisions, results, benchmarks and risks. Keep failures visible and link each to measured mitigation, revised scope, or a user-approved deferral. Critical issues affecting correctness, stability or runtime communication block advancement.

**Met on 7 December 2026.** The owner deferred P0-14 from this gate under [D-31](../DECISIONS.md). Phase 0 closed and Phase 1 started on the strength of the [closeout evidence](RESULTS.md#phase-0-closeout).

Evidence lives in [environment](ENVIRONMENT.md), [results](RESULTS.md), [benchmarks](BENCHMARKS.md) and [risks](RISKS.md). Update [decisions](../DECISIONS.md) and the root [status](../../STATUS.md) at the gate.

# Quanta development handoff

**8 December 2026.** Resume Interactive Laboratories at **P7-04, manual simulated trading**. The latest production code checkpoint is `6e33017` (P7-03). Phase 6 is complete through P6-28. Historical Replay now supports a pinned dataset, native playback and a candle chart scoped to observed events. [Current status](STATUS.md) · [Replay verification](docs/validation/PHASE-7.md#p7-03--future-data-visibility-restrictions)

## Open the project

- Start the new session in `/home/ramzi/Documents/ChatGPT/Quanta`. The primary checkout uses local branch `master`, with verified checkpoints published to remote branch `main`.
- The linked worktree at `/home/ramzi/.codex/worktrees/quanta-p2-market-data/Quanta` is clean at `a91fbee` on `codex/quanta-p2-market-data`. The earlier Quanta Lab worktree is clean at `bd9758f` on `phase-0/p0-04`. Both point to older checkpoints.
- The handoff checks used disposable profiles. Dependencies, build outputs, credentials, dataset files and screenshots stay outside Git. The ignored `Quanta-Project-Documentation.zip` is an older snapshot. Use this checkout for current documentation.

Start with [AGENTS.md](AGENTS.md), [the bootstrap](prompts/CODEX-BOOTSTRAP.md), [status](STATUS.md), [tasks](TASKS.md), [specification](docs/SPECIFICATION.md), [architecture](docs/ARCHITECTURE.md), [decisions](docs/DECISIONS.md) and the [validation plan](docs/validation/PLAN.md). The checkout carries the working specification. The original concept chat was truncated and the reconstructed parts are recorded in D-12.

## Working agreement

Codex implements, reviews and verifies directly. Do not delegate development or review to OpenCode agents. Preserve the user's OpenCode configuration. The separate opt-in in-app OpenCode Go API has native live, mock, and public discovery evidence under P0-13. [Decision D-21 and earlier workflow history](docs/DECISIONS.md)

Inspect the current root, branch, worktrees, status and remote before editing. Scope each checkpoint to the active task, run independent checks, review the staged files, and commit locally. Push verified work as a fast-forward to GitHub `main` on the existing SSH remote `git@github.com:Sleeped32/Quanta.git`. Local branch names can differ. Verify the remote ref after publication.

```sh
git rev-parse --show-toplevel
git status --short --branch
git worktree list
git remote -v
git ls-remote --exit-code origin refs/heads/main
# After confirming HEAD is the verified checkpoint and the push is a fast-forward:
git push origin HEAD:refs/heads/main
git ls-remote --exit-code origin refs/heads/main
git rev-parse HEAD
```

Keep status, the task tracker, validation evidence and the changelog current. Record technical changes in the decision log. Quanta starts with historical spot cryptocurrency research using public or imported data and simulated orders. Apply the chronological availability, immutability and privacy rules in the [research engine](docs/RESEARCH-ENGINE.md) and [security](docs/SECURITY.md) documents.

## Resume Interactive Laboratories

1. Read [P7-04 onward in the tracker](TASKS.md#phase-7--interactive-laboratories), the [product specification](docs/SPECIFICATION.md#interactive-labs-and-portfolio), the [backlog](docs/IMPLEMENTATION-BACKLOG.md#phase-7--interactive-laboratories) and the [replay contract](docs/RESEARCH-ENGINE.md#interactive-historical-replay).
2. Start from the [native replay session](apps/desktop/src-tauri/src/historical_replay.rs), the [desktop controls](apps/desktop/src/market/HistoricalReplay.tsx) and the [shared Python spot account](research/src/quanta_research/spot_execution.py). Implement long-only simulated orders using the observed event prefix and test the native submission, fill, rejection and restart paths.
3. On this machine, run `git stash list` to locate **Quanta P7-04 manual replay Python draft**. The stash at `0e17754f5381e5df8096a7e8f817e6dc89ecfe10` contains only the proposed Python settlement adapter and its two passing focused tests. Apply it to the clean checkout with `git stash apply 0e17754f5381e5df8096a7e8f817e6dc89ecfe10`. Desktop commands, UI integration and end-to-end verification are still pending. The draft is local to this Git repository.

## Verification baseline

P7-03 passed 330 automated tests, native Sway smoke and desktop-feature strict Clippy. A native replay fixture confirmed that the chart revealed each close only on release and cleared on rewind. One live public OpenCode Go discovery test is intentionally ignored by the offline gate. The existing Vite bundle-size and module-directive warnings remain. The handoff audit also rebuilt Quanta Lab and passed all 40 prototype checks, including the three Rust integration tests that require the pinned prototype Python. Git object integrity and all tracked local Markdown links and anchors passed. Phase 6 and Phase 7 task IDs match the owning backlog.

Run the same checks from the primary checkout before publishing the next checkpoint.

```sh
QUANTA_TEST_ISOLATION=1 ./scripts/check-foundation.sh --native
cargo +stable clippy --manifest-path apps/desktop/src-tauri/Cargo.toml \
  --locked --offline --all-targets --features desktop -- -D warnings
```

## Production foundation

- Build and launch the current Quanta desktop from the [README](README.md#build-and-launch-quanta).
- The workspace includes docked panels, persisted appearance, command search and keyboard navigation. [Workspace controls](docs/UI-UX.md#workspace-shell)
- Diagnostics shows the managed Python bridge, private catalog and local journal. The Jobs panel exercises the bounded synthetic Python queue. [Runtime](docs/PYTHON-RUNTIME.md#production-desktop) · [Jobs](docs/WORKER-LIFECYCLE.md#production-sample-queue)
- Trading Mentor uses OpenCode Go with GLM-5.3 and restores private conversation history. The native authenticated check completed two live turns across a restart. [Model and key setup](docs/AI-INTEGRATION.md#production-trading-mentor) · [Live evidence](docs/validation/PHASE-1.md#authenticated-trading-mentor-check)
- Use the [foundation regression gate](docs/TESTING.md#foundation-regression-gate) and the [Phase 7 verification record](docs/validation/PHASE-7.md) for interactive work. The [Phase 6 checkpoint](docs/validation/PHASE-6.md#phase-6-checkpoint) preserves the Experiment Lab evidence.

## Quanta Lab implementation map

| Area | Current files and behavior |
|---|---|
| Desktop shell | [Tauri host](prototypes/quanta-lab/src-tauri/src/main.rs), [Cargo manifest](prototypes/quanta-lab/src-tauri/Cargo.toml), [React entry](prototypes/quanta-lab/src/App.tsx) and [main-window capability](prototypes/quanta-lab/src-tauri/capabilities/window-validation.json). Tauri embeds the Vite assets using its custom protocol. Diagnostics exercises focus, viewport, clipboard, file input, scale and explicit fullscreen requests. |
| Docking and layout | [Workspace](prototypes/quanta-lab/src/Workspace.tsx) and [layout parser](prototypes/quanta-lab/src/layout.ts). Dockview hosts Explorer, Preview, Diagnostics and Inspector. The versioned local snapshot preserves tab order, groups and sizes, normalizes empty optional group collections and falls back to defaults on corruption or unsupported state. |
| Native Inspector | [Frontend bridge](prototypes/quanta-lab/src/inspector.ts), [Rust state and unit tests](prototypes/quanta-lab/src-tauri/src/inspector.rs) and [Inspector capability](prototypes/quanta-lab/src-tauri/capabilities/inspector.json). The main and Inspector windows share Rust-owned revisioned selection. The dock slot remains reserved. Return, Sway close and main-window shutdown have explicit behavior. |
| Charts | [ChartLab](prototypes/quanta-lab/src/ChartLab.tsx), [synthetic fixture and windowing](prototypes/quanta-lab/src/chartFixture.ts) and [chart styles](prototypes/quanta-lab/src/chartLab.css). Lightweight Charts 5.3.0 shows candles, EMA20, markers and volume. ECharts 6.1.0 shows canvas drawdown. Pointer movement links timestamps in both directions and Older/Newer pages the source. |
| Editors | [StrategyFlow](prototypes/quanta-lab/src/StrategyFlow.tsx), [graph snapshots](prototypes/quanta-lab/src/strategyGraph.ts), [ResearchCanvas](prototypes/quanta-lab/src/ResearchCanvas.tsx), [PythonLab](prototypes/quanta-lab/src/PythonLab.tsx) and the [native scratch editor](prototypes/quanta-lab/src-tauri/src/external_editor.rs). The workspace’s Editors button opens the three views. The chart card opens Preview. Graph nodes and canvas cards share the Rust-owned fixture selection with Explorer and Inspector. |
| Python runtime | [Rust supervisor](prototypes/quanta-lab/src-tauri/src/runtime.rs), [lifecycle probe](prototypes/quanta-lab/python/lifecycle_probe.py), [uv lock](prototypes/quanta-lab/python/uv.lock) and [Diagnostics](prototypes/quanta-lab/src/RuntimeDiagnostics.tsx). Supply the provisioned interpreter in `QUANTA_LAB_PYTHON` before launch. [Development and controlled Linux delivery](docs/PYTHON-RUNTIME.md) |
| Local IPC | [Rust host](prototypes/quanta-lab/src-tauri/src/ipc.rs), [framing](prototypes/quanta-lab/src-tauri/src/ipc/wire.rs), [Python endpoint](prototypes/quanta-lab/python/ipc_probe.py) and [Diagnostics](prototypes/quanta-lab/src/IpcDiagnostics.tsx). The compare action runs both transports. Pipes are the selected transport for the coordinator. [Contract and repeatable check](docs/LOCAL-IPC.md) |
| Workers | [Rust client](prototypes/quanta-lab/src-tauri/src/workers.rs), [Python coordinator](prototypes/quanta-lab/python/worker_queue.py), [fixture](prototypes/quanta-lab/python/worker_fixture.py) and [Diagnostics](prototypes/quanta-lab/src/WorkerDiagnostics.tsx). The queue persists synthetic jobs and verified artifacts in Quanta Lab’s app data directory. [Worker lifecycle and repeatable checks](docs/WORKER-LIFECYCLE.md) |
| Storage | [Catalog and artifact probe](prototypes/quanta-lab/python/storage_probe.py) and [headless verification](prototypes/quanta-lab/python/verify_storage.py). The optional `storage` dependency group supplies PyArrow and DuckDB. [Storage commands and evidence](docs/validation/RESULTS.md#p0-09--storage-and-reproducibility) |
| Historical data | [Binance adapter](prototypes/quanta-lab/python/market_data.py), [Tauri chart reader](prototypes/quanta-lab/src-tauri/src/market.rs) and [import and offline commands](docs/validation/RESULTS.md#p0-10--historical-data-acquisition). |
| Reference spot simulation | [Engine](prototypes/quanta-lab/python/reference_spot.py), [JSON runner](prototypes/quanta-lab/python/run_reference_spot.py) and [accounting fixtures](tests/reference/spot-accounting.json). [Reference policies and commands](docs/RESEARCH-ENGINE.md#p0-11-reference-spot-policy) |
| Structured and batch strategies | [Strategy contract and interpreter](prototypes/quanta-lab/python/spot_strategy.py), [batch evaluator](prototypes/quanta-lab/python/fast_spot.py) and [parity commands](docs/STRATEGY-FRAMEWORK.md#p0-12-strategy-contract-and-batch-boundary) |
| Optional runtime AI | [Go conversation panel](prototypes/quanta-lab/src/GoDiagnostics.tsx) and [Rust adapter](prototypes/quanta-lab/src-tauri/src/go/provider.rs). [Credential and mock commands](docs/AI-INTEGRATION.md#quanta-lab-p0-13) |

## Build and test

For production, use the [locked setup commands](README.md#production-dependency-setup) and [native build and launch](README.md#build-and-launch-quanta). The commands below rebuild and test Quanta Lab with its own locks.

Run from the repository root. The captured target is Arch/Sway 1.12 with WebKitGTK 2.54.4, Tauri 2.13.0 and Wry 0.58.2. Use the installed `+stable` Rust toolchain explicitly. At capture it was 1.100.0 and the default was 1.88.0. The frontend uses React 19.3.1, TypeScript 5.9.3, Vite 8.4.1 and pnpm 11.25.0. Check the current host against the [environment report](docs/validation/ENVIRONMENT.md).

```sh
pnpm --dir prototypes/quanta-lab install --frozen-lockfile --offline
pnpm --dir prototypes/quanta-lab build
node --test prototypes/quanta-lab/tests/strategyGraph.test.mjs
cargo +stable fmt --manifest-path prototypes/quanta-lab/src-tauri/Cargo.toml --check
cargo +stable test --manifest-path prototypes/quanta-lab/src-tauri/Cargo.toml --locked --offline
cargo +stable build --manifest-path prototypes/quanta-lab/src-tauri/Cargo.toml --locked --offline
./prototypes/quanta-lab/src-tauri/target/debug/quanta-lab
```

For Python-ready startup, provision the runtime and set `QUANTA_LAB_PYTHON` using the [development command](docs/PYTHON-RUNTIME.md#development).

The offline commands require cached dependencies. With an empty cache, omit `--offline` for the initial frozen frontend install and locked Cargo build. For desktop confirmation, run the binary in the target Wayland session, check the specific process owns a visible `xdg_shell` surface with `swaymsg -t get_tree -r`, confirm WebKit loads, and close the tested window. Use a disposable profile for corrupt storage cases and a nested compositor for resize and scale experiments.

## Recorded verification

| Check | Actual result |
|---|---|
| P0-01 | Formatting and locked builds exited 0. Two native Sway launches loaded WebKitGTK and exited 0 after close. The checker rejected an immediate `/usr/bin/false` failure. The first delegated draft failed Cargo with exit 101 due to the missing Linux icon and lacked the custom protocol feature. Codex fixed both and verified the result. |
| P0-02 | Locked frontend and Cargo builds and formatting passed. Native and nested Sway checks covered focus, keyboard and pointer, fullscreen, resize to a 356×676 CSS viewport, clipboard, 23-byte file selection and cancel, and 100%, 125% and 200% nested output scaling. The initial clipboard input method, fullscreen getter and resize-only DPR tracking exposed failures. The recorded retests passed using a temporary input device, explicit fullscreen requests and a resolution media-query listener. |
| P0-03 | Locked builds, formatting and six Rust tests passed. Drag reorder, tab moves, splits, resize, maximise and restore passed with the Wayland virtual pointer. Restart restored the saved layout, malformed state recovered, and valid empty optional groups restored. Both native Inspector windows synchronized selection in both directions. Return and close restored the panel, and main-window close cleaned up both windows. Independent layout and snapshot checks passed. |
| P0-04 | Both renderers, overlays and linked cursor passed in the target webview. Paging and resize passed, including paging within the million-observation fixture. A WebKit locale of `C` initially raised a chart error. Explicit locale and autoscale reset on paging were verified. All four synthetic inputs passed count, ordering and OHLC checks with 2,000 observations per plotted series. The locked build, six Rust tests and canonical Sway launch and close passed. |
| P0-05 | React Flow wiring, layout, restart restore and linked selection passed. Interactive chart, note and table cards and linked source navigation passed. Monaco’s bundled worker replied and Neovim save events updated the scratchpad. See the [editor evidence](docs/validation/RESULTS.md#p0-05--visual-editors-and-canvas) and [graph measurements](docs/validation/BENCHMARKS.md#p0-05--strategy-graph-scale-on-sway). |
| P0-06 | Native Sway checks passed for pinned CPython startup, missing executable and dependency, wrong version, crash and manual restart, and app close with child reaping. A relocated controlled Python prefix also passed on the primary session. [Runtime evidence](docs/validation/RESULTS.md#p0-06--python-runtime-lifecycle) |
| P0-07 | Typed requests, negotiation, progress, cancel, streamed pages and an 8 MiB artifact reference passed on pipes and a private Unix socket. Native app close reaped the active comparison child and removed its session directory. [IPC evidence](docs/validation/RESULTS.md#p0-07--local-communication) |
| P0-08 | Two FIFO slots, independent cancellation, worker crash isolation, bounded resources and coordinator recovery passed. A resumed fixture matched the uninterrupted artifact checksum. [Worker evidence](docs/validation/RESULTS.md#p0-08--workers-and-scheduling) |
| P0-09 | SQLite migration and separate restore, concurrent reads, three forced-stop publication cases and exact fresh-process replay passed. The headless probe used 10k and 1M synthetic candles on local ext4. [Storage evidence](docs/validation/RESULTS.md#p0-09--storage-and-reproducibility) |
| P0-10 | Imported, checked and rendered two days of public Binance BTC/USDT spot candles. A network-isolated native restart reopened and paged the same version. [Historical data evidence](docs/validation/RESULTS.md#p0-10--historical-data-acquisition) |
| P0-11 | Independent accounting and chronological fixtures passed. Two offline runs on the same verified P0-10 Parquet snapshot produced identical bytes and independently reconciled fills. [Reference evidence](docs/validation/RESULTS.md#p0-11--reference-engine) |
| P0-12 | Typed strategy contracts and independent indicator values passed. Batch and reference traces matched on the pinned market dataset, 10k and 100k synthetic candles. [Parity evidence](docs/validation/RESULTS.md#p0-12--strategy-contract-and-fast-engine-feasibility) |
| P0-13 | Native Go completed an authenticated two-turn streamed chat on Iceman Contributor Free. Public discovery, mocked cancellation and retry, and transcript reopen also passed. [Runtime evidence](docs/validation/RESULTS.md#p0-13--opencode-go-runtime-integration) |
| P0-14 | The initial implementation and read-only review each exited 0. The review missed the icon and protocol requirements found by independent build and feature checks. P0-02 implementation and review exited 0. P0-03 implementation exited 1 on provider quota after writing and building, and review exited 0. Codex resolved the remaining findings. |
| Handoff recheck | Frozen offline pnpm install, TypeScript and Vite build, Rust formatting, six Rust tests and locked offline Tauri build all exited 0. Vite warned about 667.24 and 679.48 kB JavaScript chunks. The interactive checks and benchmark figures are from the original Phase 0 runs. |

See [detailed results and commands](docs/validation/RESULTS.md), [benchmark method and figures](docs/validation/BENCHMARKS.md#p0-04--chart-scale-on-sway), [raw chart trials](docs/validation/evidence/p0-04-sway.json) and [known risks](docs/validation/RISKS.md). The chart trials covered 10k, 100k, 500k and 1M source observations. At 1M the median frame interval was 17 ms, per-run p95 was 22–24 ms, fixture generation took 298 ms at median, and the packed source was 56 MB. Peak sampled application process-tree PSS reached about 616 MiB across the three trials.

## Quanta Lab prototype limitations

- **P0-13 limits.** Native authenticated text and context were verified on Iceman Contributor Free. Reasoning effort controls and structured output were verified with the mock. Provision a Quanta-specific key for future live runs. [Runtime evidence](docs/validation/RESULTS.md#p0-13--opencode-go-runtime-integration)
- **P0-14 remains paused under D-31.** Controlled interruption, failed delegated tests, unavailable configured access and overlapping ownership across isolated worktrees remain unrun. Preserve the partial evidence. Any future delegation investigation requires explicit owner reauthorisation.
- **Runtime, worker and storage limits.** The worker queue uses a synthetic fixture and a bounded JSON ledger. The separate storage probe covers forced Linux process termination. Catalog integration with the worker queue, physical power-loss behavior, production packaging and user-code isolation need later verification.
- **Editor limits.** The canvas layout and Python scratchpad are session-only. Graph JSON is a prototype view snapshot. Python parsing, language-server services and execution are outside P0-05. The external editor uses one disposable file at a time.
- **Desktop limits.** One native Inspector returns to a reserved dock slot and starts docked after restart. Cross-window tab dragging and native window position restoration were outside P0-03. Physical mixed-DPI moves were outside P0-02. Nested scaling established webview behavior only.
- **Chart limits.** P0-04 measures bounded rendering of full synthetic sources. P0-10 verified DuckDB-backed chart pages for the 2,880-candle fixture. Full-history plotting, cold desktop startup, steady-state memory and production throughput remain unmeasured.

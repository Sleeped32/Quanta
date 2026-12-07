# Phase 1 validation

## P1-01 — Production monorepo

**7 December 2026 · baseline `b78e3cb`.** Tested a clean export of the staged scaffold on Arch Linux x86-64 with Node 26.13.1, pnpm 11.25.0, Cargo 1.100.0, CPython 3.14.10 and uv 0.13.7. The export started without installed dependencies or build outputs. Offline installs used the machine's existing dependency caches.

### Production scaffold

| Check | Result |
|---|---|
| `pnpm list --recursive --depth -1 --json` | Before the scaffold, the assertion found only `quanta-lab`. With the scaffold, it found the private root, `@quanta/desktop` and `@quanta/contracts` at their expected paths. |
| Cargo format and offline check against `apps/desktop/src-tauri/Cargo.toml` | Passed. Cargo compiled the dependency-free `quanta-desktop-host` library. |
| Offline `uv sync --project research` and Python import using `PYTHONPATH=research/src` | Passed. Python imported the package from the production source tree. uv used the installed CPython 3.14.10 and reported its inferred Python floor because the production floor belongs to P1-02. |

### Quanta Lab regression

In a disposable fixture, the Lab command resolved the production workspace when the nested marker was absent. Adding the marker made it resolve only `quanta-lab`. The clean export's frozen offline pnpm install populated the prototype's own `node_modules` and created no root lockfile. The locked offline uv sync provisioned the Lab with its storage dependency group. All three Lab lockfiles matched the baseline byte for byte after setup.

| Check | Result |
|---|---|
| [Handoff frontend build](../../HANDOFF.md#build-and-test) and graph tests | TypeScript/Vite built successfully, and 4 tests passed. Vite reported the existing large-chunk and dependency directive warnings. |
| Locked offline Rust test and build with `cargo +stable` | Format check and Tauri build passed. All 36 tests passed with `--include-ignored` and `QUANTA_LAB_TEST_PYTHON` set to the clean Lab environment, including IPC and worker integration. |
| [Reference tests and parity](../STRATEGY-FRAMEWORK.md#p0-12-strategy-contract-and-batch-boundary) | 19 tests passed. Exact parity passed on the 10,000- and 100,000-candle synthetic datasets. |
| `verify_market.py` and `verify_storage.py` with the locked Lab Python environment | 4 market-adapter tests and 5 storage tests passed. Storage replay reproduced the 10,000- and 1,000,000-candle fixtures. |

These are headless checks. The [Phase 0 results](RESULTS.md) hold the original Arch/Sway desktop and live provider evidence. The production scaffold contains workspace metadata and source entry points. P1-02 owns committed production lockfiles, P1-03 owns shared contract schemas, and P1-06 owns the application shell.

## P1-02 — Production dependencies and lockfiles

**7 December 2026 · baseline `a612667`.** Verified a clean export of the staged changes on Arch Linux x86-64. Production used empty package caches. Quanta Lab used the existing offline dependency caches and fresh build outputs. pnpm 11.25.0 ran on its bundled Node 24.22.3, while build commands used system Node 26.13.1. The Rust and Python checks used Rust 1.100.0, uv 0.13.7 and system CPython 3.14.10.

| Check | Result |
|---|---|
| [Production pnpm setup](../../README.md#production-dependency-setup) | The committed root lockfile was present. Frozen install passed offline, and workspace discovery returned the root, desktop and contracts packages. |
| Production Cargo and uv setup | Rust formatting and locked offline check passed. Locked uv sync selected CPython 3.14.10 without downloading an interpreter. Python imported the repository's `quanta_research` package. |
| Toolchain rejection | The production workspace rejected an incompatible Node range in a disposable fixture. The host rejected Rust 1.88, and uv rejected an explicit CPython 3.12.16 interpreter. |
| Lockfile rejection | Cargo and uv rejected missing lockfiles on the baseline. pnpm created a missing lockfile for the dependency-free baseline even with `--frozen-lockfile`, so the documented command checks that the file exists first. After deliberate manifest drift in separate fixtures, all three locked commands rejected stale locks. |

The production locks currently record workspace and project metadata. Each production feature adds its dependencies through the owning manifest and lockfile.

Quanta Lab resolved its own pnpm workspace. Its frozen pnpm install, locked uv sync with the storage group, TypeScript/Vite build, Rust format check and locked offline Tauri build passed. The 68 tests passed across Rust (36, including IPC and worker integration), frontend graph (4), reference and strategy (19), market adapter (4), and storage (5). Exact synthetic parity passed at 10,000 and 100,000 candles, and storage replay passed at 10,000 and 1,000,000 candles. Vite emitted the existing chunk-size and module-directive warnings.

All six production and Lab lockfiles remained byte-for-byte unchanged during verification. These were headless checks. The [Phase 0 results](RESULTS.md) preserve the original desktop and live provider evidence.

## P1-03 — Shared contracts

**7 December 2026 · baseline `e974947`.** The production message adapters passed the [shared contract checks](../../README.md#shared-contract-checks). TypeScript strict checking, Rust formatting and strict Clippy, and the locked pnpm, Cargo and uv setup passed.

Each adapter accepted the same eight valid fixtures and rejected the same 19 malformed fixtures. Valid cases round-tripped, including conversion of whole JSON numbers to canonical integers. A separate check with jsonschema 4.26.0 validated the draft 2020-12 schema and independently agreed with all 27 fixture outcomes. Session negotiation, framing, cancellation execution and progress ordering are outside these payload checks.

Quanta Lab's frozen frontend install, TypeScript/Vite build, four graph tests and 36 Rust tests passed. The Rust suite included IPC and worker integration with the pinned Python environment. Vite reported the existing chunk-size and module-directive warnings. Quanta Lab's lockfiles were unchanged.

## P1-04 — Nord Research tokens

**7 December 2026 · baseline `6bfbd9c`.** The [desktop browser fixture](../../apps/desktop/tests/tokens.html) failed with missing tokens before the stylesheet landed, then passed in Chromium 157 with normal and forced reduced motion and in WebKitGTK 2.54.4 under a disposable headless Sway compositor. The minimum measured contrast was 4.58:1 for the tested text pairs and 3.57:1 for the tested focus, control border and chart pairs.

The fixture also verified the default dark colour scheme, explicit theme scoping, 32 px comfortable and 28 px compact controls and rows, density-specific panel padding, UI typography, tabular numerals, and a 2 px focus width and offset. Chromium confirmed both motion durations are positive in normal mode and zero in reduced mode. The desktop package resolved `@quanta/desktop/tokens.css` to its production stylesheet after the frozen offline install. No lockfiles changed.

These checks measure the tokens on sample elements. P1-05 covers keyboard and state behavior on shared components, and P1-06 covers the production desktop shell.

## P1-05 — Shared UI components

**7 December 2026 · baseline `738952c`.** The [shared controls fixture](../../README.md#shared-ui-checks) initially failed to build because the controls were missing. After implementation, the frozen offline pnpm install, TypeScript typecheck and Vite fixture build passed. The desktop package's exported UI and CSS paths resolved in the fixture.

WebKitGTK 2.54.4 on disposable headless Sway passed eight ordered states with Wayland virtual keyboard input. Tab and Shift+Tab followed document order and skipped the disabled button. Enter submitted once and focus stayed on the busy button. Repeated Space and Enter left the submission count at one. Typing in the input cleared its invalid state and error description, kept the hint, and updated the status. Space toggled the native checkbox. The focused controls showed a computed 2 px keyboard outline. These checks exercised browser keyboard behavior and accessibility attributes.

## P1-06 — Desktop shell

**7 December 2026 · baseline `63aa234`.** The desktop Vite build initially rejected the missing production entry point. With the shell in place, strict TypeScript checking, the Vite build and the locked offline Cargo build with `--features desktop` passed. The component fixture built outside the embedded asset directory. Quanta Lab and its lockfiles were unchanged.

| Check | Result |
|---|---|
| Native launch | The production PID owned a visible `Quanta` window with `app_id=quanta` and `shell=xdg_shell` on disposable headless Sway on Arch. The embedded document logged a successful load. |
| Native layout and interaction | Visually inspected the rendered workspace at 900 px and after resizing the window to 380 px. Wayland keyboard input opened the About panel and left a visible focus ring on its button. |
| Webview keyboard and layout | A separate WebKitGTK 2.54.4 DOM check at 416 px verified Tab, Shift+Tab, About open and close, the skip link's focus transfer and no horizontal overflow. |
| Native close | Closed the window by its launched PID. The process exited 0 and the surface disappeared. |

The shared contract checks still passed in TypeScript, Python and in the default Rust build without the desktop feature. The [launch commands](../../README.md#build-and-launch-quanta) build a debug application. Workspace navigation and docking are subsequent tasks.

## P1-07 — Workspace and document navigation

**7 December 2026 · baseline `983d93a`.** The navigation test initially failed because the model was missing. Four model tests passed after implementation, covering fixed IDs, duplicate opens, independent workspace selections, close and fallback behavior, snapshot round trips and malformed saves. Strict TypeScript, Vite and the locked offline native Cargo build passed.

A Chromium browser check verified all three panel IDs through Research and Review switches and reload. It opened Strategy Studio, used Arrow Left and End to select tabs and checked visible focus, restored the selected document after reload, and used Delete to close both tabs and focus the empty state. Reopening a document reused its ID with one rendered instance. Invalid local storage recovered the default Research navigation.

## P1-08 — Dockable panels

**7 December 2026 · baseline `6e4f080`.** Dockview 8.11.1 installed offline. The dock tests initially failed because the layout codec was missing. The seven workspace tests passed after implementation, including bounded snapshot validation, trusted pane identities and independent keys. Strict TypeScript, Vite and the locked offline native build passed. Vite reported a 644 kB JavaScript chunk after adding Dockview. Quanta Lab and its lockfiles were unchanged.

| Check | Observed result |
|---|---|
| Chromium pointer and layout checks | Resized the Explorer splitter, joined Inspector to Documents, reordered the pane tabs, and dragged Inspector into a new vertical split. The reordered tabs and the new split both restored after reload. |
| Workspace and recovery | The Review layout stayed independent. Maximise and restore preserved the normal split. A malformed snapshot fell back to defaults with a notice. At 380 px, Reset layout produced a single tab group without horizontal page overflow, and Explorer still opened a document. |
| Native restart | On Arch with WebKitGTK 2.54.4 and disposable headless Sway, Wayland virtual pointer input moved the Explorer splitter from x=226 px to x=286 px. After exiting the production process and relaunching against the same isolated WebKit profile, the splitter rendered at x=286 px. Both launches rendered the embedded workspace and closed cleanly. [Virtual pointer protocol](https://github.com/swaywm/wlr-protocols/blob/master/unstable/wlr-virtual-pointer-unstable-v1.xml) |

## P1-09 — Settings and theme management

**7 December 2026 · baseline `07d3db4`.** The appearance tests initially failed because the settings module was missing. After implementation, all 12 desktop tests passed, including five for appearance defaults, round trips, invalid values, reset isolation and unavailable storage. Frozen offline pnpm install, strict TypeScript, Vite and the locked offline native build passed. Vite reported a JavaScript chunk above 500 kB. Quanta Lab and its lockfiles were unchanged.

| Check | Observed result |
|---|---|
| Fresh native profile | On Arch with WebKitGTK 2.54.4 and disposable headless Sway, Quanta launched with the Nord Research canvas colour `#2e3440` and 32 px Comfortable dock tabs. |
| Native restart | Selected Nord Research Light and Compact using the Wayland keyboard. The production process closed cleanly and relaunched against the same isolated WebKit profile. The first captured workspace used light canvas `#eceff4` and 28 px dock tabs. Reopening Settings showed both saved selections, and the local profile contained the matching version 1 preferences. |
| Browser behavior | Live selectors changed the computed palette and sizes. Reload restored the preferences. Reset returned to the defaults while preserving the selected document. Invalid stored JSON fell back safely, and a denied write left the current appearance usable with a warning. Settings fit at 380 px without horizontal page overflow. |
| Token contrast and motion | The token fixture passed in Chromium in normal and reduced-motion modes for both palettes. Minimum tested text and graphics ratios were 4.58:1 and 3.57:1 for Nord Research, and 5.40:1 and 3.74:1 for Nord Research Light. |

## P1-10 — Command palette and shortcuts

**7 December 2026 · baseline `a82110c`.** The command tests initially failed because the command catalog was missing. All 14 desktop cases, strict TypeScript, Vite and the locked offline native build passed. On headless Sway, the focused native Quanta window opened the palette via Ctrl+K, selected Results after a typed search, switched to Review, reopened and dismissed the palette with Escape, and closed cleanly. The first input attempt occurred before native focus and webview input were ready. Chromium independently verified focus restoration, wrapping arrows, empty search, Enter, pointer activation and the 380 px viewport. Vite retained its large-chunk warning.

## P1-11 — Python process management

**7 December 2026 · baseline `bff094a`.** The runtime tests initially failed because the supervisor module was absent. Locked uv sync, Rust formatting, three Rust tests, 14 desktop cases, strict TypeScript and the locked native build passed. In an isolated Sway session the production app showed Ready in Diagnostics, showed an actionable failure after the owned child was killed, and returned to Ready after keyboard activation of Restart Python. The replacement PID differed and was gone after normal window close. A separate launch with a missing interpreter displayed a safe location and permissions message while the workspace remained available. No interpreter download or provider access was used.

## P1-12 — Typed local communication

**7 December 2026 · baseline `a2a97ce`.** The coordinator transport tests began with an import failure for the absent codec. The locked Rust, Python and TypeScript checks passed with 5, 3 and 27 cases respectively. The real child negotiated v1 and answered successive typed cancellation requests with correlated unknown-job errors. Python rejected truncated, oversized, malformed and replayed frames. Rust rejected invalid lengths and envelopes and enforced one deadline across incomplete frame reads. Strict TypeScript, Vite and the locked native build passed. Headless Sway displayed the connected v1 bridge before and after a coordinator crash and manual restart. This session supports bounded request/reply operations. Job lifecycle and progress delivery are P1-16 work.

## P1-13 — SQLite catalog and migrations

**7 December 2026 · baseline `42e0673`.** The catalog tests initially failed because the production catalog and SQLite dependency were absent. Eight locked Rust tests passed. A fresh catalog reached schema 2. A v1 fixture preserved its metadata on upgrade. A conflicting schema rolled back its partial DDL and retained v1 data. A newer schema and symlinked catalog directory were rejected. An online SQLite backup was restored into a separate owner-only profile, retained the earlier fixture and refused to overwrite an existing backup. The SQLite bindings and bundled library use the versions available in the locked offline toolchain.

Strict TypeScript, Vite and the locked offline native build passed. The Sway launch displayed schema 2 in Diagnostics. Its separate local file had mode 0600, reported schema 2 to the read-only SQLite CLI, and returned `ok` from `integrity_check`.

## P1-14 — Application logging and diagnostics

**7 December 2026 · baseline `adc4eed`.** The journal tests first failed because the journal was absent. A follow-up run caught the fixture using a directory whose permissions were too broad. The fixture now opens a private child directory. All ten locked Rust tests, strict TypeScript, Vite and the locked native build passed. The tests retained the last 128 of 140 events, verified mode 0600 and rejected an injected private field without returning its contents. A native Sway launch with a synthetic private marker in the missing interpreter path showed a safe action and journal ID. Independent JSON inspection confirmed exactly code, ID and time fields, expected event ordering and absence of the injected marker.

## P1-15 — Global error recovery

**7 December 2026 · baseline `4e96532`.** The recovery-copy test first failed because the error map was absent. All 15 desktop tests, ten locked Rust tests, strict TypeScript, Vite and the embedded native build passed. Chromium dispatched a rejection containing a synthetic marker and verified safe copy and dismissal. A forced command-palette effect failure opened keyboard-focused recovery. Restore workspace preserved the selected Strategy Studio document, the active light theme, and the saved navigation bytes. Neither injected message appeared in the UI. The first locator for dismissal also matched Dockview’s unrelated alert region and was scoped to the recovery notice before retesting.

## P1-16 — Basic job scheduling

**7 December 2026 · baseline `d5875ca`.** The job tests initially failed because the production scheduler was absent. Twelve locked Rust tests passed. The scheduler kept two FIFO worker slots, accepted 16 outstanding jobs, refused a 17th and rejected a second scheduler for the same profile. Tests cancelled both queued and running jobs, verified idempotency, independently checked 85,344, and reopened persisted success and interrupted states. Startup reconciled seeded abandoned rows while preserving a prior failure. The native Sway palette opened Jobs and keyboard activation ran the sample to Succeeded. The first independent CLI query used invalid quoting. A corrected read-only query after app close returned succeeded and 85344. The fixture uses fixed synthetic input and does no market or network work.

## P1-17 — OpenCode Go provider adapter

**7 December 2026 · baseline `33ba1d7`.** The Go integration tests began with an unresolved adapter import. Sixteen offline Rust tests passed. An in-process loopback provider confirmed the exact chat route, the synthetic bearer header, a routing session, streamed fragmented UTF-8 and cancellation. The first cancellation test blocked the single-threaded Tokio executor while waiting for the test server. Running that wait on the blocking pool verified the connection closed. The text decoder rejected tool calls, oversized lines and malformed events. Key tests rejected a group-readable file and a symlink. The locked native build passed. A separate unauthenticated adapter run discovered 18 compatible models including deepseek-v4-pro. No authenticated live inference was performed for this production checkpoint.

## P1-18 — Trading Mentor

**7 December 2026 · baseline `71b71d6`.** The mentor contract test first failed because the mentor module was absent. All 17 offline Rust tests, 15 desktop tests, strict TypeScript and the locked native build passed. Two native Sway keyboard turns completed against a numeric loopback fixture. Both requested glm-5.3 with a stable routing session. The fixture recorded system and user for the first request and the completed first turn in the follow-up. Only the second request included the selected synthetic context. Tool fields were absent. A public catalog request independently matched glm-5.3. The production profile had no Quanta-specific key, so authenticated inference was verified with the loopback credential only.

## P1-19 — Conversation persistence

**7 December 2026 · baseline `cb0759c`.** The new test initially failed because a persistent mentor could not be opened. All 18 offline Rust tests passed. Strict Clippy, TypeScript, Vite and the locked native build passed. A synthetic in-flight row with partial response reopened as Interrupted. Separate live and loopback scopes had different routing IDs and records. A second writer for the same scope was rejected. In a disposable Sway profile, two GLM-5.3 loopback turns survived a full exit and appeared before any provider request on restart. A third turn reused the routing ID and included the two completed exchanges. The fixture confirmed default-off synthetic context on the third request. Read-only SQLite inspection confirmed three complete loopback rows, model ID, file mode 0600 and integrity_check ok. No live key was configured.

## P1-20 — Integration and regression checks

**7 December 2026 · baseline `433eebd`.** The regression entry point was absent at baseline. The new default suite passed 27 TypeScript contract, 15 desktop, three Python and 18 Rust cases. Strict Clippy passed for both headless and native targets. The first clean export reported a missing pnpm tarball in the export's store. Warming that store with the frozen lock and rerunning from a new export passed offline. The native command built locked assets and the desktop host and passed on Arch with Sway 1.12 and WebKitGTK 2.54.4. It opened Review and Results through the palette, ran the Python fixture to 85,344, reopened the same workspace and SQLite profile, and continued a GLM-5.3 loopback conversation with the same routing ID. Only the second of three requests included the selected synthetic context. SQLite integrity returned ok. Vite retains its 666 kB chunk warning.

## Phase 1 exit gate

**Met on 7 December 2026.** All 20 [Phase 1 tasks](../../TASKS.md#phase-1--application-foundation) passed within their recorded scope.

| Milestone criterion | Verification |
|---|---|
| Launch and restore a persistent workspace | The native app opened and closed cleanly. Workspace and document IDs, Dockview layout, theme and density survived restart in the owning checks. The final smoke run independently verified Review and Results across native processes. |
| Use settings and keyboard controls | The command palette opened with Ctrl+K and handled search, selection and dismissal. Appearance changes and restart restore passed on Sway. |
| Exercise the Python bridge and job stack | The native bridge negotiated, recovered after a crash and exposed actionable diagnostics. Tests verified FIFO limits, cancellation, interrupted rows and catalog backup and restore. The final native job result was 85,344 with a passing SQLite integrity check. |
| Use the basic conversational AI mentor | Native loopback verified explicit send, GLM-5.3 selection, context boundaries, completed follow-ups and history after restart. Adapter tests verified cancellation, bounded text and credential handling. Separate public-catalog discovery confirmed the live GLM-5.3 model ID. |
| Repeat the regression gate | The frozen offline suite passed in the workspace and a clean export with warmed caches. Strict Clippy for the native feature and the Arch/Sway regression passed. |

The regression gate uses the loopback provider. A separate [authenticated production check](#authenticated-trading-mentor-check) also passed. Phase 2 starts with the [market-data schema backlog](../IMPLEMENTATION-BACKLOG.md#phase-2--market-explorer).


## Authenticated Trading Mentor check

**7 December 2026 · baseline `f49615f`.** Built the locked production desktop and opened it twice using a disposable native Sway profile on Arch. The app loaded OpenCode Go models with the authorised Quanta credential and sent two synthetic coding questions through `glm-5.3`. The first streamed reply included a Python assertion for the expected sum of squares. After a full application exit and restart, the second streamed reply correctly recalled the synthetic fixture identifier from the first message.

The separate SQLite catalog recorded exactly two complete live turns with model `glm-5.3` and the synthetic context checkbox off. A read-only integrity check returned `ok`. The test sent synthetic content, used the existing owner-only key file through the Rust adapter, and kept output and captures outside Git. Cancellation coverage is recorded in the [loopback adapter check](#p1-17--opencode-go-provider-adapter).

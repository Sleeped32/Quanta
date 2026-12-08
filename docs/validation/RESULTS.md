# Phase 0 results

See the [task tracker](../../TASKS.md) for acceptance states.

For each task, record ID and objective, date and local revision, device/session, method, fixtures and versions, commands and exits, expected versus observed outcomes, linked artifacts, failures and limitations, decision and remaining work. Label cases as live, target desktop, headless, mock or synthetic. Distinguish a blocked case from a failed test and an unrun test. Link an independent check for every accepted result.

## P0-01 — Development environment

**Target desktop, 7 December 2026.** See the [Arch/Sway inventory](ENVIRONMENT.md). The documentation baseline is `2132650`. The smoke check requires the built Quanta Lab process to own a visible Sway `xdg_shell` surface, finish loading the embedded page in WebKitGTK and exit successfully when the window closes.

**Passed.** The static prototype at `a0ebfc4` used Tauri `2.13.0` and Wry `0.58.2`. These commands were run from the repository root in a Sway session. See P0-02 for the current build steps. [Cargo lockfile](../../prototypes/quanta-lab/src-tauri/Cargo.lock)

```sh
cargo +stable fmt --check --manifest-path prototypes/quanta-lab/src-tauri/Cargo.toml
cargo +stable build --locked --jobs 2 --manifest-path prototypes/quanta-lab/src-tauri/Cargo.toml
./prototypes/quanta-lab/src-tauri/target/debug/quanta-lab
```

- Formatting and the locked build both exited `0`. A repeat build with `--offline` exited `0` after the dependencies were cached. `ldd` resolved WebKitGTK 4.1, GTK 3 and the Wayland client library with no missing libraries.
- On two launches, `swaymsg -t get_tree -r` showed a visible `Quanta Lab` surface for the launched process. Both used `shell=xdg_shell` and `app_id=quanta-lab`. Both runs logged `quanta-lab: webview load finished` and exited `0` after a Sway close targeted at that window. The launch check rejected an immediate process failure (`/usr/bin/false`, check exit `1`).
- The initial delegated draft failed compilation with Cargo exit `101` because Tauri's Linux context generator expected `icons/icon.png`. The prototype now includes a 32×32 RGBA window icon and explicitly enables `tauri/custom-protocol` in its Cargo manifest.
- This was a debug window with an embedded HTML page. React/TypeScript and compositor interactions such as focus, resize, clipboard, file selection and scaling are P0-02 checks. Startup was exercised twice without collecting benchmark measurements.

## P0-02 — Tauri and Wayland

**Passed, 7 December 2026.** Started from `a0ebfc4`. Used Tauri `2.13.0`, Wry `0.58.2`, WebKitGTK `2.54.4`, Sway `1.12`, React `19.3.1`, TypeScript `5.9.3` and Vite `8.4.1`. The locked build embeds relative assets in the Tauri binary. Run from the repository root in a Sway session.

```sh
pnpm --dir prototypes/quanta-lab install --frozen-lockfile
pnpm --dir prototypes/quanta-lab run build
cargo +stable build --locked --jobs 2 --manifest-path prototypes/quanta-lab/src-tauri/Cargo.toml
./prototypes/quanta-lab/src-tauri/target/debug/quanta-lab
```

The frozen pnpm install, type check, Vite build, Rust formatting check and locked offline Cargo build exited `0` after dependencies were cached. The [Tauri capability](../../prototypes/quanta-lab/src-tauri/capabilities/window-validation.json) grants the main window only `set_fullscreen`.

| Check | Independent observation |
|---|---|
| Native launch and close | On the live Sway session, the app owned a visible `xdg_shell` surface, reported a finished WebKitGTK page load and exited `0` on window close. |
| Focus and keyboard | Two Quanta Lab windows in nested Sway reported opposite webview focus states, which swapped as Sway changed the focused surface. Tab showed a visible focus ring. Enter activated the fullscreen control. |
| Pointer and fullscreen | Sway seat clicks entered and exited native fullscreen. The final Exit fullscreen control also exited when fullscreen had been entered through Sway. Sway IPC confirmed the fullscreen mode changes. |
| Resize | A 360×680 floating window left a 356×676 CSS viewport. The controls stayed usable at that width. |
| Clipboard | Ctrl+C and Ctrl+V copied a synthetic token between the app's native text inputs. The initial virtual-keyboard sequence did not paste reliably. The same test passed using `ydotool` with a temporary input device. |
| File selection | The GTK chooser returned `quanta-p002-fixture.txt` with the expected size of 23 bytes. Cancel on the next dialog preserved the selection. The app displayed the basename and byte count. |
| Scale | The nested output changed between 100%, 125% and 200%. At a fixed 356×676 CSS viewport the effective WebKitGTK DPR changed from 1 to 2 at 125%, then returned to 1. The 200% check also confirmed the narrower logical viewport. |

The first fullscreen toggle and status used Tauri's Linux getter. A compositor-initiated fullscreen transition left the getter reporting the app's last request, which made the toggle take the wrong action. The two explicit fullscreen requests passed against both app-initiated and compositor-initiated state. A resize-only DPR listener also failed when scale changed while the viewport kept its CSS dimensions. The resolution media-query listener passed the fixed-viewport retest.

The active desktop outputs were both at 100%. The 125% and 200% cases ran on the nested Sway output. The WebKitGTK DPR reflects the webview's rendering scale, which can be an integer at a fractional Sway scale. Mixed-DPI physical monitor moves and performance measurements remain untested.

OpenCode implemented and reviewed the scoped change in two separate runs of `opencode run --agent build "$TASK_PROMPT"` with the existing configuration. Both exited `0`. The read-only review left the staged snapshot unchanged. Codex reproduced the fullscreen and fixed-viewport scale issues and confirmed webview focus tracking for the two-window case.

## P0-03 — Dockable workspace

**Passed, 7 December 2026.** Started from `6ffc175` and validated Dockview `8.11.1` with the [P0-02 toolchain and build commands](#p0-02--tauri-and-wayland). Interaction tests used Sway `1.12` nested over Wayland on the target desktop, with a 1256×876 logical output and a disposable WebKitGTK profile. The native window observations came from `swaymsg -t get_tree -r`, filtered to the launched process. Composed screenshots showed the panel arrangement and shared selection. Dockview layout snapshots were read from the disposable WebKit storage.

| Check | Independent observation |
|---|---|
| Docking and tab order | A Wayland virtual pointer reordered Diagnostics before Preview, moved Diagnostics into Explorer, then dropped it at the bottom of the Preview group to split that group. Moving Inspector into Explorer created an Explorer/Inspector tab stack. The saved tree confirmed each move. |
| Sash resizing and maximisation | Dragging the first sash increased Explorer from about 406 to 515 logical pixels. Maximizing Diagnostics filled the dock area. Restore returned to the split. |
| Clean restart | Closed the process with Sway and relaunched with the same disposable profile. The UI reported a restored layout. The Explorer/Inspector order, active Inspector tab, Preview/Diagnostics vertical split, group IDs and pane sizes matched the prior saved tree. |
| Corrupt snapshot | Replaced the saved JSON with malformed text while the disposable app was closed. Restart showed the recovery message and restored Explorer, Preview/Diagnostics and Inspector to their default positions. The rebuilt layout then replaced the malformed snapshot. |
| Detached Inspector | Detach produced two native `xdg_shell` surfaces owned by one process. Selecting `ETH/USDT` in Explorer updated the Inspector at revision 2. Selecting `BTC/USDT` in the Inspector updated Explorer and Preview at revision 3. The dock retained its Inspector slot. |
| Return and shutdown | The Inspector's Return to workspace button and a Sway close each restored the docked panel. Closing the main window while the Inspector was open removed both surfaces and returned process exit `0`. |

Sway's `seat cursor set` sequence activated tabs but did not complete drags reliably. Events from a virtual pointer with explicit press, motion and release reached Dockview's pointer strategy and changed the saved geometry. Detached-window movements use the compositor's ordinary window controls. The validated detach path is one Inspector with an explicit detach and return action. Restart restores its docked position. Cross-window tab dragging, detached window position restoration and chart performance are outside this checkpoint. [Dockview drag strategy](https://dockview.dev/docs/core/dnd/strategy/) · [Wayland virtual pointer protocol](https://raw.githubusercontent.com/swaywm/wlr-protocols/master/unstable/wlr-virtual-pointer-unstable-v1.xml)

The frozen pnpm install, type check, Vite build, Rust formatting check, locked offline Cargo build and six Rust tests passed. Vite reported a JavaScript chunk above its default 500 kB warning threshold. No performance measurement was made. Independent TypeScript checks covered malformed JSON, unsupported versions, a Dockview restore error, and recovery compatibility with empty optional group collections. A native restart also accepted a layout containing those empty collections. The parser normalizes them and still rejects actual floating, browser popout and edge state.

Both the delegated implementation and read-only review used `opencode run --agent build --model opencode-go/kimi-k3.1-pro "$TASK_PROMPT"`. The implementation exited `1` on the provider's five-hour usage limit after writing and building the prototype. The review exited `0` and flagged empty optional groups. Codex reproduced and corrected that case, then independently verified the integrated prototype.

## P0-04 — Financial and analytical charts

**Passed for bounded rendering, 7 December 2026.** The Quanta Lab Preview tab uses Lightweight Charts `5.3.0` for candlesticks, EMA 20, markers and a separate volume pane. ECharts `6.1.0` renders drawdown on canvas. Both receive the same 2,000-observation window from a full synthetic source. The Older and Newer controls page the source. [Scale measurements and method](BENCHMARKS.md#p0-04--chart-scale-on-sway)

- Verified both renderers on the Arch/Sway target in a nested native Wayland window. Moving the pointer over either chart placed the other chart's cursor at the same timestamp. Verified paging forward and backward within the million-observation fixture and resizing both charts from a 1436×956 output to 956×796.
- WebKitGTK reported the locale as `C`. Lightweight Charts raised `RangeError: invalid language tag: C` and drew a blank pane. An explicit chart locale restored axes and candles. Resetting autoscale when loading a window kept the full candle range visible after a scale change and paging.
- Verified OHLC ordering, chronological windows, and the complete source and plotted counts for 10k, 100k, 500k and 1M. Recorded all three scale runs. Cold startup, sustained memory stability, full-history canvas rendering and storage-backed reads remain separate investigations.

## P0-05 — Visual editors and canvas

**Passed for the prototype, 7 December 2026.** Quanta Lab’s **Editors** view runs React Flow `13.0.3` and Monaco `0.58.0` in the bundled Tauri webview. The interaction trials used nested Sway `1.12` on the Arch/Wayland target with WebKitGTK `2.54.4`. The nested output was 1252×872 at scale 1. The tester used the Wayland virtual pointer for drags, `wtype` for key input, `grim` for observation and a disposable WebKit profile for the saved graph. [Environment](ENVIRONMENT.md) · [Warm graph timings](BENCHMARKS.md#p0-05--strategy-graph-scale-on-sway)

| Check | Observed result |
|---|---|
| React Flow wiring and layout | Dragging from step 2’s output to step 3’s input added an edge. Moving step 3 kept the wire attached. Loading and fitting the 400-node fixture displayed its 399 generated edges. At editing zoom, adding step 2 to step 4 raised the count to 400 and moving step 4 kept its wires attached. |
| Graph snapshots | Graph JSON applied to the working view. Malformed JSON showed an error and preserved the two edges and moved node. Saving and restoring after a native process restart reproduced both edges and step 3 at `(560, 161)`. An independent read of the disposable WebKit store confirmed the persisted fixture IDs, edges, position and viewport. |
| Linked selection and research canvas | Selecting the ETH strategy node updated the workspace status and highlighted the ETH canvas cards. Moved the hypothesis card by its heading and its edge followed. Edited the note, toggled the BTC preview from 14 to 7 samples and expanded the ETH table. The experiment’s link selected ETH in Explorer and Inspector. The BTC chart card opened Preview and selected BTC in the same workspace. |
| Monaco Python editing | The bundled editor worker sent a message and the diff reported a change block. Native keyboard input inserted a separate Python comment, and syntax colours, line numbers and the diff updated in WebKitGTK. |
| External editor and file changes | Foot `1.28.0` opened Neovim `0.12.6` on a single disposable UTF-8 scratch file. A Neovim save and exit produced one change event and added the saved line to Monaco. Concurrent edits left the Monaco draft in place until the external version was chosen. Closing Quanta with the terminal open ended both Foot and Neovim and removed the scratch directory. |
| Native launch | The final embedded binary opened a PID-matched `xdg_shell` window on the primary Sway session, displayed the graph and canvas, received Monaco’s worker reply and exited 0 after a targeted close. |

React Flow 13 removed the `colorMode` prop. The initial TypeScript build failed on that prop, and the installed component’s CSS variables and `color-scheme` now supply the theme. Monaco’s worker replied with the original policy, but its generated stylesheet and positioned inline markup were blocked. That first native run lacked syntax colour and showed overlapping text after an external save. The retest passed with inline style elements and attributes allowed and a bundled blob worker. Script execution remains restricted to the app’s own scripts. The Neovim bridge polls the private file every 150 ms and emits changed contents to the main window. Rapid writes between observations can coalesce. The host bounds reads to 64 KiB and rejects links, non-regular files and invalid UTF-8. [Monaco ESM worker integration](https://github.com/microsoft/monaco-editor/blob/main/docs/integrate-esm.md)

The prototype uses synthetic fixtures. Canvas arrangement and Python edits last for the session. Graph snapshots cover view state and fixture IDs. Production graph semantics, canvas persistence, a Python language server and code execution require separate checks.

```sh
pnpm --dir prototypes/quanta-lab install --frozen-lockfile --offline
pnpm --dir prototypes/quanta-lab build
node --test prototypes/quanta-lab/tests/strategyGraph.test.mjs
cargo +stable fmt --manifest-path prototypes/quanta-lab/src-tauri/Cargo.toml --check
cargo +stable test --manifest-path prototypes/quanta-lab/src-tauri/Cargo.toml --locked --offline
cargo +stable clippy --manifest-path prototypes/quanta-lab/src-tauri/Cargo.toml --locked --offline --all-targets -- -D warnings
cargo +stable build --manifest-path prototypes/quanta-lab/src-tauri/Cargo.toml --locked --offline
```

The final commands exited 0 with four graph tests and eight Rust tests. Vite warned about chunks above 500 kB and the libraries’ module directives in the bundled client application.

## P0-06 — Python runtime lifecycle

**Passed for the coordinator probe, 7 December 2026.** Quanta Lab starts one owned CPython process at desktop launch. The probe checks the pinned interpreter and its locked dependency before announcing readiness. Diagnostics displays startup and exit state and can replace the child. The development tests ran on Arch Linux under nested Sway 1.12 with a disposable profile. The staged runtime ran on the primary Wayland session. [Delivery path](../PYTHON-RUNTIME.md) · [Test observations](evidence/p0-06-sway.json)

| Scenario | Observed result |
|---|---|
| Managed development environment | uv 0.13.7 provisioned CPython 3.14.10 and synchronised `packaging==25.0` from the lock. A fresh virtual environment synchronised successfully offline from the warm cache. Quanta launched the virtual environment’s interpreter directly and displayed ready on attempt 1. |
| Missing executable | An absent absolute path produced the missing executable/loader diagnosis. The native window and its webview remained usable and closed with exit 0. |
| Missing dependency | The managed base interpreter, without the virtual environment’s wheel, made the real probe exit 41. Quanta reported the missing dependency and stayed open. |
| Wrong interpreter | Managed CPython 3.12.16 made the real probe exit 42. Quanta displayed the required version and stayed open. |
| Crash and explicit restart | Sending SIGKILL to the verified Python child left Quanta open. Diagnostics displayed signal 9, and the old PID disappeared without an automatic restart. **Restart Python** moved from attempt 1 to attempt 2, reached ready with a different PID, and left one Python child. |
| App close and timeouts | Targeted Sway close exited 0 and removed the last Python PID for both provisioned layouts. Rust tests independently verified graceful EOF on restart, forced cleanup of a child ignoring EOF, malformed readiness output and a silent startup timeout. |
| Controlled Linux prefix | Exported the lock, installed the wheel offline with hash enforcement, moved the runtime prefix, and launched it from the primary Sway session with an empty executable search path. The PID-matched child used the relocated interpreter, inherited no environment, and reported ready in the actual webview. |

Quanta uses a two-second readiness deadline and gives the child 350 ms to exit after closing stdin before forcing termination and reaping it. The probe passes a single readiness marker and exercises neither research commands nor worker descendants. The verification covers one direct child, a pure-Python wheel and the target Arch host. Native research wheels and release install and rollback remain to be validated. [Delivery and remaining release checks](../PYTHON-RUNTIME.md#controlled-linux-delivery)

The frozen offline frontend install and build, four graph tests, Rust formatting, thirteen Rust tests, strict Clippy and the locked offline Tauri build exited 0. Vite reported its existing bundle-size and module-directive warnings. To repeat the host checks, use the [build commands](../../HANDOFF.md#build-and-test) and open **Diagnostics → Python runtime** after launching with the [development command](../PYTHON-RUNTIME.md#development). Repeat with an absent absolute interpreter path and the managed base interpreter. To check crash recovery, first confirm the Diagnostics PID is the app’s direct Python child before sending SIGKILL to that PID, then use the restart button and verify the replacement exits on app close.

## P0-07 — Local communication

**Passed, 7 December 2026.** Quanta Lab ran one versioned Rust/Python contract through inherited subprocess streams and a private Unix socket. Both passed the same contract checks. Framed subprocess streams are the selected coordinator transport. [Contract and reproduction steps](../LOCAL-IPC.md) · [Benchmark](BENCHMARKS.md#p0-07--local-ipc-on-arch)

| Check | Observed result |
|---|---|
| Negotiation and typed messages | Both peers selected v1 and advertised the same capabilities. The check rejected a request before negotiation, a version list without v1, a wrong envelope version and invalid or unknown commands. The session remained usable after correlated errors. |
| Progress, cancellation and streaming | Both peers emitted monotonic job progress and four ordered page events with a terminal reply. Repeating cancellation gave the same terminal state. Cancelling after completion preserved completion. |
| Artifact reference | Each peer published the 8 MiB fixture under its session root. Rust verified the opaque ID, declared length and SHA-256. Host tests rejected invalid IDs, size and digest mismatches, symlinks and hard links. |
| Malformed frames and peer loss | Both Python transports closed on zero or oversized length, invalid UTF-8, malformed JSON or envelope, and truncation. Clean EOF exited 0 and killing a negotiated peer produced EOF on the host. Host tests also reassembled a fragmented frame and verified that trickled reads and blocked writes obey whole-frame deadlines. |
| Sway and process cleanup | The primary Sway Diagnostics panel showed successful checks on both transports and the app exited 0. In the nested session, a targeted close during a second comparison reaped both Python children and removed the session directory. |
| Socket privacy | An initial native check found mode `0755` because the temporary directory inherited its default permissions. Explicit `0700` creation passed the native and cross-language checks. The socket additionally verified the Python child’s PID and UID with the kernel. |

Each measurement ran one request at a time in a small diagnostic session with a synthetic job and file. The comparison does not establish production concurrency, worker recovery, or durable artifact publication. Those boundaries belong to P0-08 and P0-09. [Raw records](evidence/p0-07-arch.json)

Verification used a frozen offline frontend install and build, graph tests, Ruff, Rust formatting, the locked offline Rust suite, strict Clippy, the Tauri build and the separate cross-language test documented in the [IPC contract](../LOCAL-IPC.md).
One initial full Rust run reported `RuntimeUnavailable` in the existing P0-06 restart test. Five sequential and eight parallel instrumented reruns passed. The cause remained unconfirmed, and the final uninstrumented suite passed.

## P0-08 — Workers and scheduling

**Passed for the synthetic worker fixture, 7 December 2026.** Quanta Lab’s worker queue uses the selected framed Python subprocess transport. The tests exercised the pinned CPython 3.14.10 environment on Arch Linux and a visible WebKitGTK 2.54.4 window on Sway 1.12. [Lifecycle and reproduction](../WORKER-LIFECYCLE.md) · [Timing](BENCHMARKS.md#p0-08--worker-lifecycle-on-arch)

| Check | Observed result |
|---|---|
| Concurrency and progress | Two jobs ran together and a third waited. Cancelling a running worker freed a slot for the oldest queued job. On Sway both progress and the queued job were visible. The tests rejected a second coordinator attempting to open the same ledger. |
| Cancellation | Cancelling a queued job prevented it from launching. The running fixture reaped after cooperative EOF. An uncooperative fixture was killed after the grace period. Repeated cancellation kept the same terminal state, and a late cancellation left a completed result intact. |
| Worker failure and budgets | An intentional crash left its sibling running and the sibling later succeeded. The Sway workspace stayed responsive during the failure. The memory fixture hit the 192 MiB address-space ceiling, and the time fixture hit its wall deadline. Failed and cancelled jobs exposed no result. |
| Checkpoint recovery | Killing the coordinator stopped its workers. The next request reopened the store, marked in-flight jobs interrupted and removed uncommitted output. On Sway job 6 kept its 2/16 checkpoint, and job 7 resumed under a new ID with the same 65 bytes and SHA-256 as an uninterrupted fixture. |
| Persistence and clean close | A targeted Sway close exited 0 during job 8, saved its interrupted state and left no staging files. The primary Sway session reopened the same store and showed the interrupted and resumed jobs. Independent byte comparison matched jobs 1 and 7. Tests reaped the child on an orderly disconnect and detected a deliberately corrupted completed artifact while retaining the valid result. |

The final locked builds, Ruff, Rust formatting, strict Clippy, four graph tests, nineteen default Rust tests and three separately invoked Python-backed contract tests all passed. The P0-07 pipe and socket comparison was rerun after sharing the framing codec. [Sanitised observations](evidence/p0-08-arch.json)

The fixture uses a small JSON ledger, an owner-only store and a fixed 16-step workload. It verifies process interruption and local recovery. The catalog and Parquet were tested separately in [P0-09](#p0-09--storage-and-reproducibility).

## P0-09 — Storage and reproducibility

**Passed for headless Quanta Lab, 7 December 2026.** On Arch Linux x86-64 and local ext4, the probe used CPython 3.14.10, SQLite 3.54.1, PyArrow 26.0.1 and DuckDB 1.5.6. It published one synthetic BTC/USDT minute series and an analytical result with SQLite as the catalog, Parquet as the immutable file format and DuckDB as the reader. [Raw sanitized results](evidence/p0-09-arch.json) · [Timings](BENCHMARKS.md#p0-09--storage-on-arch)

| Check | Observed result |
|---|---|
| SQLite migrations and integrity | A real v1 catalog held a dataset. SIGKILL after the v2 table creation and before commit left v1 intact, with an `ok` integrity check and no v2 table. The next open migrated to v2 and reopened the original dataset by ID. Catalog version 3 was rejected. WAL, FULL synchronous mode and foreign-key enforcement were checked. |
| Atomic publication and interruption | The stage is flushed, synced, decoded back and hashed. The writer renames it into the artifact directory on the same filesystem and syncs the directories before committing the SQLite references. SIGKILL during a partial stage left one pending file and zero new runs. SIGKILL after rename and before commit left one orphan and zero new runs. SIGKILL after commit left one complete, verified run and no orphan. Reopen cleaned the first two sets of residues. Retries produced one run per tested recipe and preserved the previously completed result. |
| Concurrent reads | A read-only SQLite transaction held its earlier snapshot while a new run waited to commit. A DuckDB query of the previously published input returned the expected 9,000 eligible rows while the writer waited. A new SQLite snapshot saw both runs and a second writer was rejected. |
| Rejection and restore | A malformed Parquet stage and an invalid candle schema were rejected with no new run. Startup rejected a same-size altered file, a missing file, a symlink and an altered manifest. A SQLite backup plus the immutable artifacts restored into a separate directory and passed a fresh-process replay. Publishing a longer input version preserved the original run and input. |
| Analytical correctness and replay | At both 10,000 and 1,000,000 candles, Parquet readback preserved the UTC minute grid and chronological order. DuckDB checked OHLC bounds, unique timestamps and the exact availability cutoff. The result matched independent integer sums for 9,983 and 999,983 eligible rows. Across three fresh stores per size, the dataset and run IDs and both files' SHA-256 checksums matched. Each fresh process reopened the original input and result by ID before replaying the stored cutoff. |

Dataset IDs hash sorted, compact UTF-8 JSON containing the schema, synthetic input description and exact Parquet SHA-256. Run IDs use the same encoding and include the dataset ID, UTC cutoff, engine source SHA-256, runtime versions and output SHA-256. A change to the recorded source, runtime or file encoding can produce a new identity. The probe establishes exact replay within the measured runtime. The fixture uses fixed-point integers and excludes observations until their candle closes.

From the repository root, run the checks with a disposable store on ext4.

```sh
lab="$PWD/prototypes/quanta-lab"
uv sync --project "$lab/python" --locked --group storage --python /usr/bin/python3.14 --no-build
TMPDIR=/var/tmp "$lab/python/.venv/bin/python" "$lab/python/verify_storage.py"
```

The suite prints a sanitized JSON report after five passing checks and removes its disposable stores. A second run in a fresh uv environment with networking disabled matched every non-timing field in the saved report. SQLite comes from the selected interpreter or system. Use the recorded SQLite version when comparing run IDs. Once the pinned wheels are cached, add `--offline` to the locked sync. The storage dependency group is optional for the previous desktop diagnostics. The TypeScript/Vite build, four graph tests, Rust formatting, locked Tauri build and all 22 Rust tests also passed. The build still reports Vite chunk-size and module-level directive warnings.

Verified scope covers Linux process interruption and a single app-owned writer. Physical power-loss, disk exhaustion, multi-writer operation, production backup policy, worker-ledger integration and rendering a live dataset through the desktop remain open.

## P0-10 — Historical data acquisition

**Passed, 7 December 2026.** Quanta Lab acquired Binance spot BTC/USDT one-minute candles for 1–2 January 2025. The 2,880 observations span 00:00 UTC on 1 January through 23:59 UTC on 2 January, with the final candle available at 00:00 UTC on 3 January. The archive and the separate market-data endpoint both responded without credentials. [Binance Spot archive format](https://github.com/binance/binance-public-data/) · [Public Spot API](https://github.com/binance/binance-spot-api-docs/blob/master/faqs/market_data_only.md) · [Raw observations, URLs and digests](evidence/p0-10-arch.json)

| Scope | Observed result |
|---|---|
| Live acquisition | Both daily ZIPs matched their published SHA-256 checksums. The first import published 1,440 rows. The incremental import fetched only the second archive and published 2,880 rows under a new ID. The earlier Parquet remained readable by its original ID, and every earlier row matched the extended version. A repeat fetched zero pages. A fresh two-page import reproduced the extended ID and Parquet digest. |
| Live validation | A separate DuckDB audit found 2,880 unique UTC opens, zero gaps, and zero OHLC, volume or availability violations. The first three timestamps and exact OHLCV values matched a separate query to the public Binance Spot API. The extended Parquet was 89,705 bytes. |
| Fixture validation | Four Python checks covered shuffled rows, exact duplicates, conflicting duplicates, incomplete-candle exclusion, gaps, malformed ZIP/OHLC, checksum failure, 429/503 retry and exhaustion, preservation after a failed append, and reads during a writer transaction. No rate limit or incomplete candle was observed in the live archives. |
| Native and offline | The Tauri binary opened a visible native window on Sway 1.12 with WebKitGTK 2.54.4. Preview rendered candles, BTC volume and drawdown with dataset ID prefix `5edb73521010`. After a clean close, the same app launched in a fresh Linux network namespace with only a down loopback interface and no routes. It reopened rows 881–2,880 under the same ID. Older rendered 1–880 and Newer restored 881–2,880. Both launches exited 0 after a targeted Sway close. |

The adapter verifies the paired archive checksum, checks a single bounded CSV member, parses post-2024 Spot timestamps in microseconds and stores UTC milliseconds. It retains exact OHLCV as integers using eight decimal places and makes each observation available at the next minute boundary. It collapses identical completed rows and rejects conflicting duplicates and any uncovered minute. Live pages are daily archives. The prototype retries transient 429, 5xx and transport failures up to three attempts, with bounded backoff and support for short numeric `Retry-After` values.

From the repository root on Arch, import the first day and append the second. Use the same application data root for both runs.

```sh
lab="$PWD/prototypes/quanta-lab"
data_root="${XDG_DATA_HOME:-$HOME/.local/share}/org.quanta.lab/market-lab"
uv sync --project "$lab/python" --locked --group storage --python /usr/bin/python3.14 --no-build
"$lab/python/.venv/bin/python" "$lab/python/market_data.py" "$data_root" 2025-01-01
"$lab/python/.venv/bin/python" "$lab/python/market_data.py" "$data_root" 2025-01-02
"$lab/python/.venv/bin/python" "$lab/python/verify_market.py"
QUANTA_LAB_PYTHON="$lab/python/.venv/bin/python" \
  unshare --user --map-current-user --net "$lab/src-tauri/target/debug/quanta-lab"
```

Build the desktop with the [handoff commands](../../HANDOFF.md#build-and-test). Preview opens the stored history automatically. The chart reads a committed SQLite snapshot, verifies the selected manifest and Parquet bytes, and queries a page of up to 2,000 observations in DuckDB. Older and Newer stay on the same dataset version. The historical Preview uses actual candles, volume and drawdown. The shared Inspector and synthetic benchmark still use their existing fixture selections.

The two live days and archive adapter are an architecture fixture for one instrument and interval, with an import range capped at 14 days from 1 January 2025. Exchange coverage beyond the tested days, sustained ingestion and cold-disk or end-to-end render latency were not measured. P0-09's storage scenarios were rerun successfully after adding the read-only snapshot and shared candle publisher. The P0-09 run IDs in its historical evidence include that checkpoint's source digest.

## P0-11 — Reference engine

**Passed, 7 December 2026.** The headless Quanta Lab simulator implements one long-only BTC/USDT spot account with completed-minute signals, next-open market fills, configurable quote fees and slippage, integer accounting, and deterministic decision and valuation traces. CPython 3.14.10 on Arch Linux passed ten independent fixture tests with networking disabled. [Execution and accounting policy](../RESEARCH-ENGINE.md#p0-11-reference-spot-policy) · [Hand calculations](../../tests/reference/spot-accounting.json) · [Raw evidence](evidence/p0-11-arch.json)

| Fixture | Independently expected final equity (USDT) | Observed result |
|---|---:|---|
| Rising, 100 buy → 120 sell, 0.1% fees | 1,197.60239760 | Exact. Bought 9.99000999 BTC. Buy fee 0.99900100 USDT and sell fee 1.19880120 USDT. |
| Falling, 100 buy → 80 sell, 0.1% fees | 798.40159840 | Exact. Realized loss 201.59840160 USDT. |
| Constant, two fills at 100, 0.1% fees | 998.00199800 | Exact. Loss equaled the two rounded fees. |
| No trade, changing marks | 1,000.00000000 | Exact. Cash stayed constant, with no position or fills. |
| End of input with an open position | 1,098.90109890 | Exact. 98.90109890 USDT unrealized. The final sell signal remained unfilled and was cancelled. |

An independent rational-arithmetic oracle checked the full-capital fee example and brute-forced the largest affordable integer quantity across 27 budget, price and fee combinations. Additional fixtures checked adverse slippage in both directions, rounded partial-sale cost basis, invalid quantities, insufficient cash and inventory, same-candle stop/target rejection, missing next opens, duplicate events, invalid input ordering and availability, warm-up and undefined returns. A modified future-only suffix left the preceding observations, orders and marks unchanged. The fixtures reconciled cash, marked holdings, equity, and realized plus unrealized P&L at every applicable mark, with zero tolerance in integer units.

A separate offline run used the full 2,880-candle P0-10 catalog snapshot. It bought and sold 0.01 BTC with a 10-basis-point quote fee and 15-basis-point slippage. Fraction-based arithmetic using the Spot API opens recorded in P0-10 independently matched both fills and the final 995.72912736 USDT. Each of the two independent fixture runs and two independent catalog runs reproduced its own result bytes and SHA-256 with networking disabled. The raw evidence records the pinned dataset ID, engine and scenario fingerprints, rounded fills and result hashes. [P0-10 data provenance](#p0-10--historical-data-acquisition)

The reference checkpoint covers the Python simulator and JSON runner. Desktop run controls, forced liquidation, higher-timeframe signals, advanced orders, risk ratios and fast-engine parity are outside this checkpoint. The five storage checks, four market-adapter tests, four frontend tests, TypeScript/Vite build and all 22 Rust tests passed on the same checkout.

## P0-12 — Strategy contract and fast-engine feasibility

**Passed for the bounded spot prototype, 7 December 2026.** The compiler validated schema and component versions, typed input ports, acyclic dependencies, fixed allocation and a canonical revision. Independent fixtures checked SMA, EMA, Wilder RSI, threshold and crossover values, including warm-up and unavailable conditions. The built-in Python component changed a reference strategy decision as expected and batch mode rejected the strategy before execution. [Contract and commands](../STRATEGY-FRAMEWORK.md#p0-12-strategy-contract-and-batch-boundary) · [Strategy definition](../../tests/reference/spot-strategy-v1.json) · [Raw evidence](evidence/p0-12-arch.json)

| Check | Observed result |
|---|---|
| Exact parity | The pinned 2,880-candle Binance spot dataset and 10,000- and 100,000-candle synthetic fixtures matched across all conditions, decisions, order states and reasons, fills, marks and equity. On the pinned dataset, both engines produced 123 order records with 30 fills, 93 insufficient-cash rejections and final equity of 931.72839664 USDT. Integer and Boolean comparisons were exact. |
| Time and compatibility | A changed future suffix left earlier condition states, decisions, fills and marks intact. Empty input, end-of-data cancellation, configuration warm-up, unaffordable entries, unsupported schemas and ports, cycles, missing inputs and duplicate IDs were covered. Batch mode rejected gaps, duplicate candles, and Python components. The reference kept its P0-11 gap and repeat behavior. |
| Feasibility | At 100,000 candles, median batch wall time was 1,102 ms including preparation and 581 ms with prepared input reused. Reference median was 2,299 ms. The batch scope stays capped at 100,000 single-instrument contiguous candles. Production memory, native acceleration and broader strategy parity remain unmeasured. |
| Regression and replay | The nine strategy tests and ten reference tests passed with networking disabled. The full pinned CLI payload matched after excluding evaluator-selection and source-fingerprint fields. The legacy scheduled rising-price CLI retained its previous result SHA-256. The storage and market-adapter checks, frontend build, four frontend tests, and 22 Rust tests also passed. |

The performance measurements include full in-memory trace generation. The timing excludes Parquet I/O, CLI serialization and desktop rendering. The result establishes a reusable batch path for the measured contract. [Benchmark details](BENCHMARKS.md#p0-12--batch-strategy-on-arch)

## P0-13 — OpenCode Go runtime integration

**Passed for native authenticated text and streaming, 7 December 2026.** Quanta Lab Diagnostics now has a Rust-owned Go Chat Completions adapter and a native conversation view. Tests ran on Arch Linux, Sway 1.12 and WebKitGTK 2.54.4. [Configuration and commands](../AI-INTEGRATION.md#quanta-lab-p0-13) · [Sanitized evidence](evidence/p0-13-arch.json)

| Check | Observed result |
|---|---|
| Public Go model discovery | The unauthenticated catalog returned HTTP 200 with 37 entries. The adapter’s text Chat Completions filter selected 18 compatible entries, 13 advertising reasoning effort and nine advertising structured output. The native panel displayed live choices and disabled Send without a Quanta key. An initial probe with Python’s default HTTP user agent returned 403. The native client identifies itself as Quanta Lab and discovery succeeded. |
| Native mock conversation | The native panel streamed a reply and completed it. A second turn sent just the completed pair and new prompt. Stop closed the loopback connection and retained the partial reply. Retrying sent an identical payload and replaced the same local turn. Restart restored the two completed turns. |
| Context, reasoning and structured mock | Selecting the synthetic catalog preview added only that fixed summary. The mock returned a validated JSON summary. The native turn indicated reasoning data had arrived, and only that flag was retained. Rust tests confirmed the advertised reasoning option on the wire, malformed and duplicate structured fields, and failure on unexpected tool calls. |
| Error and persistence paths | Native discovery with only a down loopback interface and no routes showed a network error and created no conversation. Loopback tests covered rate limit and retry, early EOF, redacted diagnostics, auth/entitlement/quota and stale-model errors, file permission refusal, reopen as interrupted, and protection from a second app process overwriting the transcript. Mock and live profiles used separate private files. |
| Initial credential gate | The first checkpoint had no Quanta key-file override or default key. Public discovery worked while Send stayed disabled. The follow-up below used an explicitly supplied Quanta key in a temporary owner-only file. |

Twelve Go tests passed in a loopback-only network namespace alongside all 22 existing Rust tests. Rust formatting, strict Clippy, the locked Tauri build, the TypeScript/Vite build, four frontend tests, 19 strategy/reference tests, five storage tests and four market-adapter tests also passed. The native mock, mock reopen, online public catalog and network-isolated launches each exited 0 after a targeted window close. [Phase 0 criteria](PLAN.md#p0-13--opencode-go-runtime-integration)

### Authenticated follow-up

| Check | Observed result |
|---|---|
| Account and model | Authenticated Go catalog and usage requests returned HTTP 200. The five-hour rolling allowance was rate-limited before and after the check. The authenticated catalog advertised zero text input/output prices for Iceman Contributor Free and SubQ Savant 1.4 Free. Iceman advertised Chat Completions and SubQ advertised Responses. Only these zero-price models were probed. |
| Provider routing and stream compatibility | The first native Iceman attempt failed before text. Wire diagnostics for both free models returned HTTP 400 `MissingSessionID`. Quanta now sends the documented stable `x-opencode-session` header. The routed Iceman stream returned HTTP 200 with a null `tool_calls` field. The decoder now accepts null and empty tool markers while rejecting actual calls. |
| Native authenticated text and context | A longer response streamed partial text and ended before completion. Quanta preserved it. Two short Iceman turns then completed in the Sway app. The first returned the requested synthetic two-word phrase, and the follow-up returned its second word. During the follow-up, saved streaming text was observed before the completed answer. The conversation retained one routing ID across both turns. The final app exited 0 after closing its native window. |
| Cost and capability | A separate short Iceman wire probe completed with two text deltas and the provider reported zero cost. The chosen model advertised reasoning with no selectable effort values and no structured output. Live text and context passed. Reasoning effort and structured output retain their previous mock evidence. |

The two new Go regressions checked legacy transcript migration, routing identity across restart/retry, and empty tool fields. All 36 Rust tests passed in the loopback-only namespace, along with strict Clippy and the locked Tauri build. The temporary key file was removed after verification. [Live observations](evidence/p0-13-live-arch.json) · [Provider routing requirements](https://opencode.ai/docs/console/harnesses/#sessions)

## P0-14 — Development delegation

**Partial live evidence, 7 December 2026.** OpenCode `2.4.5` was discovered and `opencode run --help` confirmed support for `--agent`. The disposable `phase-0/opencode-smoke` worktree started clean on baseline `2132650` with no remotes. The implementation prompt allowed only the Quanta Lab smoke files and prohibited commits, configuration changes and external Git operations.

The implementation invocation `opencode run --agent build "$TASK_PROMPT"` exited `0`. It created the seven allowed source and lockfile paths, and the CLI reported exit `0` for lockfile generation and formatting. Codex independently inspected the staged paths, confirmed `git diff --cached --check` passed, and inspected the native build inputs. The app build and launch are part of P0-01.

A separate read-only review used the same exact invocation and exited `0`. Comparing `git write-tree`, `git diff`, the untracked file list, HEAD and branch before and after confirmed the checkout stayed read-only. The review reported no actionable findings. The build contradicted its assessment of the draft by failing on the missing icon. `cargo +stable tree --locked --offline -e features -i tauri` also showed that the draft did not enable `custom-protocol` through defaults, contrary to the review. Both issues were addressed in Quanta's local checkout and independently verified for P0-01.

P0-03 added a live provider quota failure. The controlled interruption, failed delegated test, unavailable configured access and overlapping ownership cases remain unrun. No project OpenCode job was active at handoff, and Codex independently finished P0-03 after the implementation invocation stopped on quota. The owner deferred P0-14 from the exit gate under [D-31](../DECISIONS.md). It remains paused under the [direct development workflow](../DELEGATION.md).

## Phase 0 closeout

**7 December 2026 · baseline `0986925`.** Phase 0 closed after review of the recorded evidence against the [revised exit gate](PLAN.md#phase-0-exit-gate).

| Gate requirement | Accepted evidence |
|---|---|
| Arch/Sway launch, desktop interactions, docking, charts and editors | [P0-01](#p0-01--development-environment), [P0-02](#p0-02--tauri-and-wayland), [P0-03](#p0-03--dockable-workspace), [P0-04](#p0-04--financial-and-analytical-charts), [P0-05](#p0-05--visual-editors-and-canvas). |
| Runtime, IPC and worker isolation and recovery | [P0-06](#p0-06--python-runtime-lifecycle), [P0-07](#p0-07--local-communication), [P0-08](#p0-08--workers-and-scheduling). |
| Immutable storage, public market data and offline reopen | [P0-09](#p0-09--storage-and-reproducibility), [P0-10](#p0-10--historical-data-acquisition). |
| Independent accounting and the bounded fast-engine contract | [P0-11](#p0-11--reference-engine), [P0-12](#p0-12--strategy-contract-and-fast-engine-feasibility). |
| Live in-app Go | [P0-13 authenticated follow-up](#authenticated-follow-up). |
| Owner-approved scope change | [D-31](../DECISIONS.md) defers [P0-14](#p0-14--development-delegation) with partial evidence and four unrun cases. |

Fresh baseline checks passed on the existing Arch checkout with cached dependencies and the pinned Quanta Lab Python.

| Check | Result |
|---|---|
| Frozen offline pnpm install and TypeScript/Vite build | Exited 0. Vite reported large chunks and dependency module directives. |
| `node --test prototypes/quanta-lab/tests/strategyGraph.test.mjs` | 4 passed. |
| Rust format check, locked offline tests with `QUANTA_LAB_TEST_PYTHON` and `--include-ignored`, and locked offline Tauri build | 36 tests passed, including the IPC and worker integration cases. Formatting and build exited 0. |
| [Reference tests and parity commands](../STRATEGY-FRAMEWORK.md#p0-12-strategy-contract-and-batch-boundary) | 19 tests passed with the documented module path. Exact parity passed on 10,000 and 100,000 synthetic candles. |

Desktop interactions, live Binance acquisition and authenticated Go results use the original evidence above. Production limits and follow-on checks remain in [risks](RISKS.md) and [handoff](../../HANDOFF.md#quanta-lab-prototype-limitations). Phase 1 started with the [P1-01 monorepo kickoff](../IMPLEMENTATION-BACKLOG.md#p1-01-kickoff).

## Handoff recheck

**7 December 2026.** Ran from the primary checkout at `4f42592287d4db3ba357ed3cddc41a13f8b3706b`, with existing caches. These commands exited `0`.

| Check | Command | Result |
|---|---|---|
| Frozen frontend install | `pnpm --dir prototypes/quanta-lab install --frozen-lockfile --offline` | Lockfile current, pnpm 11.25.0 |
| TypeScript and Vite | `pnpm --dir prototypes/quanta-lab build` | Type check passed and Vite 8.4.1 built the assets. JavaScript chunks of 667.24 and 679.48 kB exceeded the default warning threshold. |
| Rust formatting | `cargo +stable fmt --manifest-path prototypes/quanta-lab/src-tauri/Cargo.toml --check` | Passed |
| Rust unit tests | `cargo +stable test --manifest-path prototypes/quanta-lab/src-tauri/Cargo.toml --locked --offline` | 6 passed, 0 failed, 0 ignored |
| Tauri build | `cargo +stable build --manifest-path prototypes/quanta-lab/src-tauri/Cargo.toml --locked --offline` | Debug build succeeded |

The handoff was documentation-only. Desktop interactions and benchmark results above come from the original task runs. The handoff check also resolved all 124 relative Markdown links and heading references across the 12 edited documents, parsed the saved chart trial JSON and passed the Git whitespace check.

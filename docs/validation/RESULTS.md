# Phase 0 results

See the [task tracker](../../TASKS.md) for acceptance states.

For each task, record ID and objective, date and local revision, device/session, method, fixtures and versions, commands and exits, expected versus observed outcomes, linked artifacts, failures and limitations, decision and remaining work. Label cases as live, target desktop, headless, mock or synthetic. Distinguish a blocked case from a failed test and an unrun test. Link an independent check for every accepted result.

## P0-01 — Development environment

**Target desktop, 7 December 2026.** See the [Arch/Sway inventory](ENVIRONMENT.md). The documentation baseline is `2132650`. The smoke check requires the built Quanta Lab process to own a visible Sway `xdg_shell` surface, finish loading the embedded page in WebKitGTK and exit successfully when the window closes.

**Passed.** Quanta Lab uses Tauri `2.13.0` and Wry `0.58.2`. Run these commands from the repository root in a Sway session. [Cargo lockfile](../../prototypes/quanta-lab/src-tauri/Cargo.lock)

```sh
cargo +stable fmt --check --manifest-path prototypes/quanta-lab/src-tauri/Cargo.toml
cargo +stable build --locked --jobs 2 --manifest-path prototypes/quanta-lab/src-tauri/Cargo.toml
./prototypes/quanta-lab/src-tauri/target/debug/quanta-lab
```

- Formatting and the locked build both exited `0`. A repeat build with `--offline` exited `0` after the dependencies were cached. `ldd` resolved WebKitGTK 4.1, GTK 3 and the Wayland client library with no missing libraries.
- On two launches, `swaymsg -t get_tree -r` showed a visible `Quanta Lab` surface for the launched process. Both used `shell=xdg_shell` and `app_id=quanta-lab`. Both runs logged `quanta-lab: webview load finished` and exited `0` after a Sway close targeted at that window. The launch check rejected an immediate process failure (`/usr/bin/false`, check exit `1`).
- The initial delegated draft failed compilation with Cargo exit `101` because Tauri's Linux context generator expected `icons/icon.png`. The prototype now includes a 32×32 RGBA window icon and explicitly enables `tauri/custom-protocol` in its Cargo manifest.
- This was a debug window with an embedded HTML page. React/TypeScript and compositor interactions such as focus, resize, clipboard, file selection and scaling are P0-02 checks. Startup was exercised twice without collecting benchmark measurements.

## P0-14 — Development delegation

**Live configured CLI, 7 December 2026, in progress.** OpenCode `2.4.5` was discovered and `opencode run --help` confirmed support for `--agent`. The disposable `phase-0/opencode-smoke` worktree started clean on baseline `2132650` with no remotes. The implementation prompt allowed only the Quanta Lab smoke files and prohibited commits, configuration changes and external Git operations.

The implementation invocation `opencode run --agent build "$TASK_PROMPT"` exited `0`. It created the seven allowed source and lockfile paths, and the CLI reported exit `0` for lockfile generation and formatting. Codex independently inspected the staged paths, confirmed `git diff --cached --check` passed, and inspected the native build inputs. The app build and launch are part of P0-01.

A separate read-only review used the same exact invocation and exited `0`. Comparing `git write-tree`, `git diff`, the untracked file list, HEAD and branch before and after confirmed the checkout stayed read-only. The review reported no actionable findings. The build contradicted its assessment of the draft by failing on the missing icon. `cargo +stable tree --locked --offline -e features -i tauri` also showed that the draft did not enable `custom-protocol` through defaults, contrary to the review. Both issues were addressed in Quanta's local checkout and independently verified for P0-01.

Interruption, failed delegated tests, unavailable configured access, and overlapping task ownership across isolated worktrees remain unrun. The next P0-14 check is a controlled failed test and interruption in a disposable worktree, followed by diff and exit-status verification.

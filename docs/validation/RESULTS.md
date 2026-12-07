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

## P0-14 — Development delegation

**Live configured CLI, 7 December 2026, in progress.** OpenCode `2.4.5` was discovered and `opencode run --help` confirmed support for `--agent`. The disposable `phase-0/opencode-smoke` worktree started clean on baseline `2132650` with no remotes. The implementation prompt allowed only the Quanta Lab smoke files and prohibited commits, configuration changes and external Git operations.

The implementation invocation `opencode run --agent build "$TASK_PROMPT"` exited `0`. It created the seven allowed source and lockfile paths, and the CLI reported exit `0` for lockfile generation and formatting. Codex independently inspected the staged paths, confirmed `git diff --cached --check` passed, and inspected the native build inputs. The app build and launch are part of P0-01.

A separate read-only review used the same exact invocation and exited `0`. Comparing `git write-tree`, `git diff`, the untracked file list, HEAD and branch before and after confirmed the checkout stayed read-only. The review reported no actionable findings. The build contradicted its assessment of the draft by failing on the missing icon. `cargo +stable tree --locked --offline -e features -i tauri` also showed that the draft did not enable `custom-protocol` through defaults, contrary to the review. Both issues were addressed in Quanta's local checkout and independently verified for P0-01.

Interruption, failed delegated tests, unavailable configured access, and overlapping task ownership across isolated worktrees remain unrun. The next P0-14 check is a controlled failed test and interruption in a disposable worktree, followed by diff and exit-status verification.

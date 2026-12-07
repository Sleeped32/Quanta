# Phase 0 environment

**Captured 7 December 2026** for P0-01 on the target Arch Linux desktop. The local documentation baseline is `2132650`.

| Capture | Value |
|---|---|
| Arch, kernel and compositor | Arch Linux rolling, x86-64, Linux `7.3.6-arch1-2`, Sway `1.12`, `XDG_SESSION_TYPE=wayland`. The session also provides an X11 display. Two active 1920×1080 outputs at scale `1.0`. |
| Hardware and storage | Intel Core i3-1125G4, 8 logical CPUs, 15 GiB RAM reported by `free -h`, ext4 on NVMe. |
| Rust and Cargo | Default Rust/Cargo `1.88.0`. Installed `stable` Rust/Cargo `1.100.0`, selected explicitly for Quanta Lab with `+stable`. GCC `16.2.1`, `base-devel` `1-2`, pkgconf `3.0.11`. |
| Tauri native libraries | `pkg-config` found WebKitGTK and JavaScriptCoreGTK `2.54.4`, GTK 3 `3.24.52`, libsoup 3 `3.8.1`, OpenSSL `4.1.1` and both AppIndicator implementations. Arch packages for librsvg, curl, wget and file are installed. |
| Optional desktop prerequisites to revisit | Arch package checks found neither `appmenu-gtk-module` nor `xdotool`, both listed in the general [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/). Recheck if a later spike needs the corresponding menu or X11 features. |
| Node and pnpm | Node `26.13.1`, npm `12.2.3`, pnpm `11.25.0`. P0-02 verified the [frontend lockfile](../../prototypes/quanta-lab/pnpm-lock.yaml) with a frozen install. |
| Python and uv | Python `3.14.10`, uv `0.13.7`. P0-06 also provisioned managed CPython 3.14.10 and locked packaging 25.0. |
| Git | Git `2.56.1`. `git rev-parse --show-toplevel` resolved to the intended Quanta workspace. `git remote -v` was empty, and the documentation ZIP is preserved outside the index by the local Git exclude. |
| OpenCode | CLI `2.4.5`. `opencode run --help` exposes `--agent`. See [results](RESULTS.md) for the configured Build agent check. |

Inspection used `rustup toolchain list`, explicit `+stable` version checks, `pkg-config --modversion`, `pacman -Q`, `swaymsg -t get_version`, `swaymsg -t get_outputs`, `lscpu`, `free -h`, `findmnt` and `lsblk`. See [results](RESULTS.md) for the exact build and launch commands.

P0-02 also used a nested Sway `1.12` running as a native Wayland client of the target session with the Wayland backend, Pixman renderer and XWayland disabled. `swaymsg`, `wtype`, `ydotool` and `grim` were used for interaction and observation. Output scale changes were confined to the nested output.

P0-05 reused Arch, Sway, WebKitGTK, Tauri, Rust and pnpm at the versions above. The nested interaction session used a 1252×872 logical output at scale 1 with the Wayland backend, Pixman and XWayland disabled. Foot `1.28.0` hosted Neovim `0.12.6` for the external-editor check. See the [P0-05 benchmark](BENCHMARKS.md#p0-05--strategy-graph-scale-on-sway) for the graph workload.

P0-06 used the same Arch, Sway, WebKitGTK and host build tools. Native failure and recovery checks used nested Sway at 1252×872 logical pixels, scale 1. The relocated Python prefix ran in the primary session. [Runtime evidence](RESULTS.md#p0-06--python-runtime-lifecycle)

P0-08 reused the Arch, Sway, WebKitGTK and pinned CPython toolchain. The native lifecycle trials used a disposable profile at 1252×872 logical pixels and scale 1 in nested Sway. The primary session reopened the same disposable worker store. [Worker evidence](RESULTS.md#p0-08--workers-and-scheduling)

# Phase 0 benchmarks

Targets are in the [validation plan](PLAN.md#measurement-targets).

For each benchmark record task, revision/environment, cold or warm state, fixture and fingerprint, dataset and rendered counts, concurrency, repetitions, method, median and tail, memory and CPU convention. Include practical impact and any unresolved target. Save sanitized raw measurements as local evidence.

## P0-04 — Chart scale on Sway

7 December 2026. Arch Linux, Intel Core i3-1125G4, WebKitGTK 2.54.4, Sway 1.12. Sway ran nested over the target Wayland session at 1436×956 logical pixels, scale 1. Lightweight Charts 5.3.0 and ECharts 6.1.0 ran inside the production-built frontend in a debug Tauri host. All three trials ran in one process after the initial chart load. Each trial generated its four fixtures sequentially.

| Source observations | Observations per series | Packed fixture | Generate median (ms) | Lightweight Charts update median (ms) | ECharts update median (ms) | Both charts ready proxy, median (ms) | Frame median range (ms) | Per-run frame p95 range (ms) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 10,000 | 2,000 | 0.56 MB | 3 | 19 | 9 | 66 | 16 | 19–29 |
| 100,000 | 2,000 | 5.6 MB | 28 | 21 | 7 | 94 | 16–17 | 24–34 |
| 500,000 | 2,000 | 28 MB | 115 | 27 | 10 | 88 | 16–17 | 21–30 |
| 1,000,000 | 2,000 | 56 MB | 298 | 18 | 7 | 72 | 17 | 22–24 |

Generate time includes cooperative yields while filling seven Float64 values per observation from seed `0xc0ffee`. The raw fixture marker is the generator's final state. Engine update times measure the synchronous data and series updates. The ready proxy measures through two animation frames after both updates. Each frame distribution contains 30 intervals during scripted linked cursor updates. Those intervals measure the browser's frame cadence and include compositor scheduling. [Raw trial measurements](evidence/p0-04-sway.json)

Sampling at approximately 150 ms covered the app and its two WebKit descendants. Proportional set size started at roughly 342, 481 and 513 MiB across the trials and peaked at 487, 527 and 616 MiB. The process tree averaged about 115%, 108% and 99% of one CPU during the runs. These runs do not establish a steady-state memory ceiling or attribute growth to individual engines. The observed median frame intervals were near 60 FPS with occasional slower frames. Large-source generation took about 300 ms at one million observations. Keep the plotted window bounded and measure storage-backed access before widening it.

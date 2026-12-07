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

## P0-05 — Strategy graph scale on Sway

7 December 2026. Arch Linux, Intel Core i3-1125G4, WebKitGTK 2.54.4 and Sway 1.12. The nested Wayland output used Pixman at 1252×872 logical pixels and scale 1. React Flow 13.0.3 ran in the production-built frontend of the debug Tauri host. Three warm trials per fixture ran in one process after opening the Editors view. Each trial mounted a fresh fixture, fitted all nodes, and moved the viewport every animation frame for 120 intervals. The measurements describe the webview and compositor’s frame cadence.

| Nodes | Edges | Layout ready median (range), ms | Pan median frame interval, ms | Frame p95 across trials, ms | Largest frame interval, ms | Highest process-tree PSS, MiB |
|---:|---:|---:|---:|---:|---:|---:|
| 3 | 1 | 26 (26–27) | 16 | 18 | 24 | 390 |
| 400 | 399 | 160 (158–202) | 29–30 | 34 | 40 | 554 |

The layout proxy starts when the generated nodes are submitted and ends at the first animation-frame callback after React Flow measures them. Timings exclude the initial lazy import. PSS was sampled roughly every 150 ms across the Tauri and WebKit process tree. CPU use, as a percentage of one logical CPU over each roughly 7.4-second sample window, averaged 17.8–18.5% for the three-node graph and 74.5–82.9% for the 400-node graph. Those windows include layout, the camera fit, panning and wait time. PSS also includes the loaded workspace and chart code. [Raw trial records and fixture fingerprints](evidence/p0-05-sway.json)

The fitted 400-node graph stayed usable and its pan cadence fell to about 33–34 frames per second. Its fresh layout took 158–202 ms, above the general 100 ms interaction target. Opening and manipulating that fixture confirms basic feasibility. The measured cost warrants profiling before setting production limits, particularly for dense graphs and canvases with many interactive cards. Cold start, graphs above 400 nodes and canvases beyond the four fixture cards remain unmeasured.

Vite’s lazy editor chunks were 258.37 kB for React Flow and the Editors view and 3,136.19 kB for the Monaco view with its bundled worker, minified before gzip. The kB figures describe bundled JavaScript, with CSS and the icon font measured separately by Vite.

## P0-07 — Local IPC on Arch

7 December 2026. Arch Linux x86-64, Intel Core i3-1125G4, CPython 3.14.10 and Rust 1.100.0. The headless comparison used one Rust debug process with three paired trials. A fresh Python process served each transport, with request traffic after a v1 handshake. The order was pipes first, socket first, then pipes first. Each side ran 1,000 sequential echo round trips. The artifact measurement starts at the reference request and includes writing, renaming and verifying the synthetic 8 MiB file. [Raw records](evidence/p0-07-arch.json)

| Transport | Spawn + handshake range (ms) | Echo median range (µs) | Per-trial echo p95 range (µs) | Artifact publish + verify range (ms) |
|---|---:|---:|---:|---:|
| Inherited pipes | 130.6–271.1 | 28.2–56.3 | 55.6–79.9 | 146.3–207.3 |
| Private Unix socket | 132.0–155.8 | 32.8–36.7 | 61.8–82.7 | 133.2–261.4 |

The final nested Sway trial reported median echo intervals of 40.8 µs for pipes and 46.3 µs for the socket, with p95 values of 84.3 and 104.6 µs. The primary Sway spot check reported p95 intervals of 61.5 µs and 64.3 µs, respectively. Both transferred the same verified artifact by reference. The headless probes include framing, serialisation and OS scheduling, and the artifact timing also includes local file I/O. The measured costs support either transport for these small messages. Quanta chose pipes for the desktop-owned process lifecycle. These short runs leave production concurrency, cold package startup and resource scaling unmeasured.

## P0-08 — Worker lifecycle on Arch

7 December 2026. Arch Linux x86-64, Intel Core i3-1125G4, CPython 3.14.10 and a Rust debug host. Three independent, headless contract runs used a fresh coordinator and store on each run. Each run used two FIFO slots and the same synthetic fixture with 16 steps and a 160 ms worker tick. The host requested a snapshot about every 30 ms.

| Measurement | Observed range | Phase 0 target |
|---|---:|---:|
| Submit until the first progress from both workers was observed | 304.9–306.0 ms | ≤ 500 ms |
| Cancel until the cooperative worker reached its reaped terminal state | 30.5–30.7 ms | ≤ 2 s |
| Cancel until the uncooperative worker reached its reaped terminal state | 303.9–304.3 ms | ≤ 2 s |

These timings include scheduler and transport overhead and are quantised by host polling. The WebKit view polls every 150 ms, and the separate Sway trial observed progress, crash isolation and recovery without measuring display latency. This workload measures lifecycle behavior at a two-slot limit. Production throughput and resource use remain unmeasured. [Raw observations](evidence/p0-08-arch.json)

## P0-09 — Storage on Arch

7 December 2026. Arch Linux x86-64, Intel Core i3-1125G4, local ext4, CPython 3.14.10, SQLite 3.54.1, PyArrow 26.0.1 and DuckDB 1.5.6. The headless probe ran three trials per size, each with a fresh catalog and Parquet directory. The DuckDB aggregate used one thread and a fresh in-memory connection after the file had already been read, with the host page cache left in place. No chart was rendered. [Raw measurements and checksums](evidence/p0-09-arch.json)

| Input candles | Parquet bytes | Row groups | Generate median (range), ms | Publish median (range), ms | DuckDB aggregate median (range), ms | Fresh-process replay median (range), ms |
|---:|---:|---:|---:|---:|---:|---:|
| 10,000 | 110,791 | 2 | 5.1 (1.7–5.9) | 20.9 (20.4–23.8) | 12.5 (11.8–12.9) | 295.8 (284.7–316.1) |
| 1,000,000 | 10,747,358 | 123 | 129.7 (104.5–162.5) | 347.7 (345.5–357.1) | 44.9 (43.6–45.6) | 370.4 (367.7–398.6) |

Publish includes compression, stage sync, full Parquet readback, SHA-256, rename, directory sync and SQLite commit. The replay timing includes CPython process startup, catalog integrity checks, reading the persisted artifacts and recomputing the result. The output Parquet contained one row and was 810 bytes at both sizes. The generated series compresses predictably. This probe did not measure cold-disk reads, process memory, CPU use, real-data compression or chart latency.

## P0-10 — Historical spot reads on Arch

7 December 2026. Three warm trials per page on Arch Linux x86-64 and ext4, with CPython 3.14.10, SQLite 3.54.1 and DuckDB 1.5.6. Each timed call opened a SQLite read snapshot, checked the file checksum, started a fresh in-memory DuckDB connection with one thread, ran the drawdown and window projection and materialized Python rows. The 89,705-byte Parquet contained all 2,880 live observations. [Raw timings](evidence/p0-10-arch.json)

| Plotted rows | Median (range), ms |
|---:|---:|
| 2,000 | 24.0 (23.6–43.8) |
| 880 | 24.3 (15.1–29.9) |

These are backend wall times in a warm Python process. They exclude native subprocess startup, IPC, painting, and cold storage. CPU and memory were not instrumented in this check.

## P0-12 — Batch strategy on Arch

7 December 2026. Arch Linux x86-64, Intel Core i3-1125G4, CPython 3.14.10, one warm process with a network namespace. Validated exact full-trace parity before each three-trial series. The same SMA/EMA crossover and RSI threshold graph ran with 10-basis-point quote fees and 15-basis-point adverse slippage. Full batch time includes validating and fingerprinting the input. Prepared batch time reuses that work. External data reads, synthetic data generation, comparisons, hashing the result, and serialization were outside the timed intervals. [Raw timings](evidence/p0-12-arch.json)

| Dataset | Reference median (range), ms | Full batch median (range), ms | Prepared batch median (range), ms |
|---|---:|---:|---:|
| 2,880 Binance spot candles | 57.7 (54.7–65.9) | 24.0 (23.4–24.6) | 11.3 (10.9–18.8) |
| 10,000 synthetic candles | 212.7 (210.9–230.1) | 91.3 (83.1–104.6) | 46.3 (43.2–75.0) |
| 100,000 synthetic candles | 2,298.7 (2,174.2–2,343.8) | 1,102.0 (980.1–1,117.0) | 580.9 (550.5–614.6) |

The process high-water RSS was approximately 331 MiB for the entire verification program with both paths' traces retained for comparisons. It establishes neither a per-engine peak nor a production memory ceiling. Cold startup, multi-strategy throughput and other TA workloads remain unmeasured.

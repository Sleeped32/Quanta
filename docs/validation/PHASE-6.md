# Experiment Lab validation

See the [task tracker](../../TASKS.md#phase-6--experiment-lab) and [fast replay and experiment contract](../RESEARCH-ENGINE.md#fast-mode-and-experiment-lifecycle).

## P6-01 — Production fast research engine

A pinned close-mean fixture with nonzero fees and slippage produced identical decisions, orders, fills, marks, metrics and analytical traces in the fast and reference engines. A gap was rejected by the fast path and replayed by the reference path. A 5,000-candle synthetic SMA-200 fixture replayed three times per engine and matched the full result apart from engine and configuration provenance. Median in-process run time was 0.742 seconds fast and 1.679 seconds reference, including verified Parquet reads and analytics. These timings cover one configuration, excluding worker startup and report serialization.

In native Results, selecting Fast contiguous replay launched the worker and reopened the completed artifact with its fast engine identity. The locked native Foundation gate with isolation tests enabled passed 266 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P6-02 — Engine compatibility detection

Preflight and execution produced matching decisions for contiguous candles, a market gap and delayed availability. Both rejected custom Python strategies or components before loading a runtime. Native Results rejected fast replay for a gapped pinned dataset before worker launch. Choosing the reference engine and running again completed and reopened the result as an event-driven replay.

The locked native Foundation gate with isolation tests enabled passed 268 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P6-03 — Cross-engine equivalence

Five production tests compared complete result artifacts after normalising only their two engine identity fields. Fixtures covered EMA/SMA/RSI graphs with fixed and capped cash sizing, execution rounding and fees, protective exits, zero starting equity and rejected orders, end-of-data cancellation, and earlier decisions, fills and marks after a future suffix changed. Separate worker runs produced distinct engine-specific artifact IDs, and repeating fast replay returned the original verified ID. All nine fast and compatibility tests passed in a network-isolated process.

The locked native Foundation gate with isolation tests enabled passed 273 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P6-04 — Experiment queue

Rust queue tests verified FIFO dispatch, the sixteen-request limit, exclusive profile ownership, per-job cancellation, failed-worker isolation and durable completed and pending rows. Reopening marked the previous running request interrupted and started the oldest waiting request. In native Results, two submissions on a pinned 18,000-candle fixture showed the first Running and the second Queued. The SQLite records showed the second started after the first completed. Both reopened the same byte-identical result artifact.

The locked native Foundation gate with isolation tests enabled passed 275 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P6-05 — Parallel research workers

Queue integration tests held two worker processes active, cancelled one without stopping its peer, refilled its slot and recorded independent failed and successful outcomes. Returning to the same profile preserved pending jobs and marked both previously active requests interrupted. In native Results, the 18,000-candle fixture showed two running jobs and a third waiting. SQLite timestamps confirmed overlap and FIFO refill. All three submitted configurations produced the same checksum-verified result.

The locked native Foundation gate with isolation tests enabled passed 275 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P6-06 — Resource budgets and concurrency limits

A production queue integration fixture persisted a one-worker limit, rejected a three-worker limit and held the second request until the first exceeded its one-second wall budget. The second worker verified that the operating system applied its 256 MiB address-space ceiling. In native Results, an 18,000-candle reference replay saved a one-second budget, displayed Time limit exceeded and left no result artifact.

The locked native Foundation gate with isolation tests enabled passed 276 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P6-07 — Progress and intermediate results

A 540-candle production fixture reported the preparing, replaying, analyzing and saving phases. Replay snapshots advanced at 256, 512 and 540 completed marks with the expected intermediate equity, fill count and final UTC mark. Enabling the callback preserved the complete result. A Rust integration fixture checked that two active worker snapshots were returned independently. Native Results showed 15,104 of 18,000 bars, 1,000 USDT of intermediate equity and zero settled fills during a real replay. The job then opened its completed artifact.

The locked native Foundation gate with isolation tests enabled passed 277 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P6-08 — Cancellation and checkpointing

A worker test cancelled immediately before the final artifact link, retained the checksum-verified candidate, and reused it on a retry without replay. A different configuration recomputed the result. Cancellation before replay produced no checkpoint. Rust integration preserved independent retry records and reaped an experiment that ignored cancellation after the five-second grace. In native Results, job 1 was cancelled during replay. Job 2 recorded job 1 as its source, replayed the immutable inputs and completed. The published result matched the checkpoint SHA-256 and shared its local inode.

The locked native Foundation gate with isolation tests enabled passed 280 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P6-09 — Batch backtesting

Queue integration tests rejected invalid and duplicate dataset IDs and an over-capacity batch without partially admitting its jobs. Successful admission preserved the dataset selection order and a shared batch ID. In native Results, selecting two pinned BTCUSDT versions queued two workers. Their catalog records held identical settings apart from dataset identity, and both completed on their respective inputs with independently verified result checksums.

The locked native Foundation gate with isolation tests enabled passed 281 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P6-10 — Parameter constraints and search spaces

Python tests verified integer range endpoints, explicit choices, canonical identity across equivalent declarations, relational comparisons and a zero-candidate region. Invalid domains, parameter names, constraint references and overlarge spaces were rejected. The native search-space editor validated the default six combinations and displayed all six as eligible, with a stable space ID and the first candidate.

The locked native Foundation gate with isolation tests enabled passed 284 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P6-11 — Exhaustive grid search

Planner tests enumerated each eligible combination once, preserved the base configuration, and rejected empty, over-capacity and inapplicable-period grids. The queue test verified shared grid identity and distinct stored parameters. Native Results submitted all six combinations of three periods and two fee settings. Every completed result matched its stored candidate and its checksum, and dispatch preserved the canonical candidate order.

The locked native Foundation gate with isolation tests enabled passed 287 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P6-12 — Seeded random search

Tests reproduced a constrained sample using the same seed and changed the sample using a different seed. They verified distinct candidates, bounds on the trial count, and rejection of invalid seeds. Native Results queued three of six eligible candidates with seed 42. The saved search declaration and seed reconstructed the same ordered trial configurations. All three published results matched their configurations and SHA-256 identities. A native grid regression also verified all six trial configurations and result checksums through the shared search command.

The locked native Foundation gate with isolation tests enabled passed 289 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P6-13 — Optuna intelligent search

Planner tests verified that changing prior observed net returns changes subsequent proposals. The same seed and observations reproduced the trial sequence. Sparse constraints exercised distinct feasible candidates even after a failed trial. The queue integration ran two four-trial studies against the same pinned synthetic spot series. Both reproduced the ordered parameters and result IDs. Each catalog observation matched its replay’s net-return ratio, and every saved artifact passed its SHA-256 check.

Native Results submitted and completed three seeded trials. The saved declaration and observations reproduced the candidates, and all three result checksums matched. The short fixture produced zero net return in each native trial. The separate planner test exercised differing observed objectives.

The locked Foundation gate with isolation tests enabled passed 292 automated tests and the Sway smoke check. Desktop-feature strict Clippy and the Markdown link audit passed. Vite retained its bundle-size and module-directive warnings.

## P6-14 — Multi-objective optimisation

Planner tests changed the drawdown observations while holding net return fixed and observed different proposals. The same seed and observations reproduced the proposals. A trial with an undefined objective consumed its candidate and supplied no feedback vector.

The production queue ran a four-trial return-and-drawdown study and reconstructed every candidate in order from the saved feedback. Each objective pair matched the metrics in its verified result artifact. The same queue reproduced single-objective search and reopened a legacy P6-13 declaration using its saved return.

Native Results selected both objectives and completed three seeded trials on 48 synthetic candles. Each objective pair matched its exact replay metric at floating-point precision, and the saved declaration reproduced the candidate sequence and all three SHA-256 result IDs.

The locked native Foundation gate with isolation tests enabled passed 294 automated tests and the Sway smoke check. Desktop-feature strict Clippy and the Markdown link audit passed.

## P6-15 — Pareto analysis

A queue fixture verified that trade-offs, negative-return candidates with zero drawdown and duplicate objective pairs remain on the frontier when nondominated. A candidate tied on drawdown with lower return was dominated. Cancelled trials and completed trials with missing objectives remained visible outside the comparison. A retry and an unrelated study could not change the result. The fixture pushed the original trials out of the recent queue and reopened the complete study with its result IDs intact.

Native Results reopened the three-trial P6-14 study in a disposable profile. Trial 1 had both the highest return and lowest drawdown and appeared alone on the frontier. Trials 2 and 3 were dominated. The table showed the saved parameters, observations and result controls for all three.

The locked native Foundation gate with isolation tests enabled passed 295 automated tests and the Sway smoke check. Desktop-feature strict Clippy and the Markdown link audit passed.

## P6-16 — Robustness-first objectives

An exact-arithmetic fixture ended 26% ahead overall and recorded a −20% worst-window return. Tests verified unequal window sizes, a replay without fills, too few equity marks and a window with zero starting equity.

The production queue reconstructed the ordered candidates of a four-trial robustness study and independently checked the scores against the replay marks. Native Results selected the new objective and completed three trials on a 48-candle fixture. Independent calculations matched all three stored scores and SHA-256 result IDs.

The locked native Foundation gate with isolation tests enabled passed 298 automated tests and the Sway smoke check. Desktop-feature strict Clippy and the Markdown link audit passed.

## P6-17 — Chronological dataset partitions

A verified minute fixture produced three nonoverlapping versions with a shared identity and parent. A training candle that arrived after the next window began was excluded. Candles that opened at a boundary entered the next window. Identical cutoffs reproduced all child IDs and the parent checksum remained valid. Invalid cutoffs, empty windows and partitioning an existing held-out child were rejected. A forced failure while linking the second artifact left the catalog with only the source record. A Rust test accepted search on verified training data and rejected validation, test and tampered manifests.

Native Market Explorer split a 48-candle fixture at 00:15 and 00:30 UTC into train, validation and test versions of 15, 15 and 18 candles. Native Results displayed the Test role and its fixed-backtest control, with parameter search reserved for training.

The locked native Foundation gate with isolation tests enabled passed 301 automated tests and the Sway smoke check. Desktop-feature strict Clippy and the Markdown link audit passed. After that gate, a focused partition rerun verified SQLite connection cleanup, and the TypeScript and native builds verified the final UTC text entry used in the interactive check.

## P6-18 — Walk-forward validation

Test instrumentation observed two training candidates followed by one held-out replay in each fold. The held-out outcomes were negative and the selected parameters still came from the higher training return. An availability fixture excluded a training candle that arrived past the cutoff. When both candidates had undefined training returns, execution stopped before the held-out window. The saved report and linked replays reopened by checksum.

Native Results completed 14 replays across two folds on 48 synthetic candles. Both selected period 20 with a zero basis-point fee, and both 12-candle held-out runs returned zero during indicator warm-up. Their selected parameters, pinned dataset IDs and SHA-256 references matched the report. A separate real worker run with periods 2, 3 and 5 produced held-out returns of about 1.59% and 3.52% and reproduced the full report hash on rerun.

The locked native Foundation gate with isolation tests enabled passed 303 automated tests and the Sway smoke check. Desktop-feature strict Clippy and the Markdown link audit passed.

## P6-19 — Monte Carlo resampling

Hand-calculated fixtures verified that each sampled block stayed on one side of a missing interval and preserved consecutive returns. The same seed reproduced every path outcome and another seed changed the draws. A three-step path truncated its final block and matched the expected compounded return and maximum drawdown. A zero opening baseline broke block continuity. The persistence check verified the pinned replay and dataset IDs, reproduced the report checksum and rejected a request above the step budget.

Native Results generated 128 paths of 47 steps from blocks of eight returns with seed 42. The pinned replay supplied 40 eligible blocks. A repeat run reconstructed the same paths and SHA-256 report ID.

The locked native Foundation gate with isolation tests enabled passed 305 automated tests and the Sway smoke check. Desktop-feature strict Clippy and the Markdown link audit passed. The subsequent Python suite and focused resampling tests passed with the added persistence fixture.

## P6-20 — Statistical uncertainty analysis

A five-path fixture verified linearly interpolated 5th, median and 95th percentiles for both return and drawdown. It counted two losses and matched independently calculated Wilson bounds. Constant, zero-loss and all-loss fixtures retained defined endpoints. Invalid outcomes were rejected. A persistence fixture reopened the linked resampling report, reproduced the analysis checksum and rejected a modified source artifact.

Native Results analyzed the 128-path report from P6-19. It counted 56 simulated losses and recorded a 43.75% loss rate with Wilson bounds of about 35.46% and 52.40%. Independent percentile and Wilson calculations matched the stored values, and a rerun reproduced the report checksum.

The locked native Foundation gate with isolation tests enabled passed 309 automated tests and the Sway smoke check. Desktop-feature strict Clippy and the Markdown link audit passed.

## P6-21 — Parameter sensitivity analysis

A matched fixture reproduced a +10 percentage-point change for period across two fee levels and a −5 point change for fee across two periods. An isolated candidate with unmatched controls did not contribute a pair. Tests rejected mixed pinned datasets, skipped undefined returns and verified a reproducible stored report. The queue supplied original completed trials while preserving the total trial count and excluding manual retries.

Native Results analyzed the saved three-trial Optuna study. It found one matched comparison at a 10-basis-point fee. Changing period from 10 to 20 raised net return by about 24.5753 percentage points. The original exact return ratios and the saved report checksum verified the displayed comparison.

The locked native Foundation gate with isolation tests enabled passed 312 automated tests and the Sway smoke check. Desktop-feature strict Clippy and the Markdown link audit passed.

## P6-22 — Component ablation studies

The graph fixture verified that the target’s boolean replacement changed its compiled revision while preserving other nodes and graph settings. Numeric targets and unreachable conditions were rejected. A paired replay on the same pinned data changed the baseline from one fill to zero when the entry output was fixed false. The draft and published baseline forms produced the same variant revision and metrics, and the source revision stayed intact. Rerunning an identical request reproduced the report and linked result checksums.

Native Results queued a paired study for a saved structured draft. Setting the entry condition false changed the baseline from one fill to zero and lowered net return by 24.5 percentage points on the synthetic fixture. The two replay checksums matched, the pinned data and execution settings agreed, and the draft was preserved.

The locked native Foundation gate with isolation tests enabled passed 314 automated tests and the Sway smoke check. Desktop-feature strict Clippy and the Markdown link audit passed.

## P6-23 — Execution-cost sensitivity

Scenario tests verified additive fee and slippage settings, unchanged pinned inputs and execution policies, and rejection of negative, empty or out-of-range requests. A four-replay fixture produced positive fee and slippage attribution and lower combined net return than baseline. The saved report and each scenario verified by checksum, and rerunning the unchanged request reproduced the report ID.

Native Results added 10 basis points of fee and 10 basis points of slippage on a 48-candle fixture. The baseline, fee, slippage and combined cases all used the same dataset. Independent checks verified each cost configuration, replay checksum and exact return delta. Combined net return fell by about 0.8159 percentage points against baseline.

The locked Foundation suite with isolation tests enabled passed 316 automated tests. The initial Sway smoke run persisted Research as the active workspace, although it had opened Results. The same binary passed the native Sway smoke check on rerun. Desktop-feature strict Clippy and the Markdown link audit passed.

## P6-24 — Experiment lineage

A saved-job fixture reopened a child dataset and its parent, followed the retry link in both directions, and recovered the original trial group, seed and parameters. The result check recovered the stored engine fingerprint. After its artifact bytes were corrupted, the view retained the dataset and queue links and marked the artifact unavailable.

Native Results inspected the saved execution-cost job by ID. The view recovered its pinned source dataset with the candle and Parquet checksums, its 900-second and 4096-MiB budget, and the verified study artifact with four replay links.

The locked native Foundation gate with isolation tests enabled passed 317 automated tests and the Sway smoke check. Desktop-feature strict Clippy and the Markdown link audit passed.

## P6-25 — Reusable experiment templates

A queue fixture saved a named replay, rejected blank and duplicate names, and reopened the template after restarting the scheduler. The exact rerun retained the configuration and its 60-second and 1024-MiB budget. An override replaced only the dataset, and both jobs retained the template reference. An invalid dataset ID was rejected.

Native Results saved the completed four-scenario execution-cost study as a named template. The rerun retained its exact configuration and reproduced the original study report checksum. Experiment lineage identified the template and original source job.

The locked native Foundation gate with isolation tests enabled passed 318 automated tests and the Sway smoke check. Desktop-feature strict Clippy and the Markdown link audit passed.

## P6-26 — Research command centre

Navigation tests verified command-palette discovery, opening the centre alongside Results, persisting both tabs and restoring their selected view. Existing saved workspace snapshots still open Results by default. The shared Review queue hook avoids overlapping polls and supplies the same experiment rows to both documents.

Native Sway opened Research Command Centre through the palette and displayed five completed jobs. Selecting a cost study opened the specific saved report in Results. Both Review tabs persisted and the selected Results tab was restored on a native restart.

The locked native Foundation gate with isolation tests enabled passed 319 automated tests and the Sway smoke check. The Markdown link audit passed.

## P6-27 — Optimisation visualisations

Projection tests verified a finite axis when all objective values are equal, fixed the non-axis parameters before populating heatmap cells and preserved holes for unsampled combinations. Saved reports expose original trial ordinals and return outcomes from verified replays. The numerical tables remain available alongside the navigation controls.

Native Results displayed three return-and-drawdown points with one frontier marker, plotted the three trials in original order, and loaded the period-by-fee heatmap. The saved observations matched the result IDs and parameter combinations, and the report checksum verified.

The locked native Foundation gate with isolation tests enabled passed 321 automated tests and the Sway smoke check. Desktop-feature strict Clippy and the Markdown link audit passed.

## P6-28 — Interrupted-job recovery

The reopen fixture kept a stale replay as Interrupted and returned a reserved Optuna slot without a selected candidate to Queued. Recovery preserved the source job, exact configuration and resource budget, rejected a duplicate in-flight recovery, and recorded a fresh replay when no checkpoint existed. The checkpoint worker test exercised reuse of verified publication bytes and the recovery marker.

Native Sway reopened a disposable profile with a stale running job and a ready checkpoint generated by the production replay. The source row became Interrupted. Recover created a linked attempt, recorded checkpoint reuse and reproduced the original result SHA-256. The interrupted source remained visible in lineage.

The locked native Foundation gate with isolation tests enabled passed 322 automated tests and the Sway smoke check. Desktop-feature strict Clippy and the Markdown link audit passed.

## Phase 6 checkpoint

P6-01 through P6-28 are recorded as passed in the [task tracker](../../TASKS.md#phase-6--experiment-lab). The checkpoint covers replay equivalence, pinned searches and held-out folds, bounded jobs, reproducible resampling and recovery. Interactive runtime, timed playback and manual orders are tracked in Phase 7.

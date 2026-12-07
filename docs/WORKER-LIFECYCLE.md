# Worker lifecycle

P0-08 uses a local Python coordinator with two FIFO process slots. Quanta Lab starts the coordinator on the first worker-queue request, using the selected framed subprocess transport and the pinned Python environment. The **Diagnostics → Worker queue** view submits the bundled synthetic fixture, shows progress, and offers cancellation or resume for eligible jobs. [Validation evidence](validation/RESULTS.md#p0-08--workers-and-scheduling)

## Scheduling and ownership

The coordinator is the single writer of an owner-only worker store at `worker-lab` under Quanta Lab’s app data directory. An exclusive lock prevents a second coordinator from opening the same store. Each job has an increasing ID, a fixed workload version, a bounded step count and its own directory. Python runs each fixture as a separate child with a cleared environment. The webview can choose only the built-in scenarios.

| State | Meaning and next transition |
|---|---|
| Queued | The manifest is committed and the job starts in FIFO order when a slot opens. A cancellation makes it cancelled. |
| Running | A worker owns one slot. Progress follows checkpoints. The coordinator sets a final state after reaping it. |
| Succeeded | A verified result exists and the ledger records its byte count and SHA-256. Recovery rechecks the result before exposing it. |
| Failed | The worker exited unexpectedly, exceeded its budget or failed artifact validation. The coordinator removes incomplete output. |
| Cancelled | A queued job was removed or a running child was reaped after cancellation. Repeating cancellation preserves the terminal state. |
| Interrupted | A coordinator or desktop shutdown broke execution. The verified checkpoint can seed a new job ID, which records its source without altering the old job. |

Normal jobs have five seconds of wall time. The time-limit fixture has one second and intentionally ignores the cancellation channel. Cancellation closes the worker’s stdin and escalates after 250 ms if the process remains alive. Workers are started with a 192 MiB address-space ceiling and a 1 MiB per-file write ceiling. The memory fixture checks that a deliberate allocation above the limit fails. Linux’s parent-death signal stops a running fixture if the coordinator is killed. [Python resource limits](https://docs.python.org/3.14/library/resource.html) · [Linux parent-death signal](https://man7.org/linux/man-pages/man2/PR_SET_PDEATHSIG.2const.html)

## Checkpoints and artifacts

Workers stage and rename each checkpoint in their own directory. The coordinator validates the workload’s deterministic checkpoint digest and commits snapshots through a flushed temporary manifest and atomic rename. It verifies staged result bytes and their digest, renames the result, then commits a successful state. On reopen, it marks queued or running jobs interrupted, keeps valid checkpoints and removes incomplete output. Missing or damaged completed results are reported as failed. A resumed normal job produces the same verified artifact bytes as an uninterrupted run.

The store holds up to 64 synthetic jobs. This checkpoint covers process interruption and local recovery of the fixture. P0-09 owns the storage stack, migration testing and production artifact formats. Physical power-loss recovery remains untested. The resource ceilings and parent-death signal provide process controls for trusted fixtures. Running user-authored code still requires the [security design’s isolation controls](SECURITY.md).

## Production sample queue

Open **Jobs**, then choose **Run sample job** after the Python bridge connects. The native scheduler admits up to 16 outstanding jobs and gives the oldest two available slots. Each isolated Python process computes a fixed sum of squares, with a five-second wall deadline, a memory and CPU limit, and Linux parent-death handling. The catalog records the checked result or an explicit terminal state. Use **Cancel** on an outstanding row. On shutdown or reopen Quanta marks unfinished rows Interrupted and keeps completed results. Arbitrary Python, research artifacts and checkpoint resume are outside this sample workload. [Production evidence](validation/PHASE-1.md#p1-16--basic-job-scheduling)

## Reproduce

Provision the [Python environment](PYTHON-RUNTIME.md#development) and start Quanta Lab. Under **Diagnostics → Worker queue**, submit two normal jobs and a third to observe the FIFO limit. The crash, memory and time fixtures exercise failure with other work present. Cancel either a running or queued job. When closing with active work, reopen using the same profile to inspect interrupted jobs and resume a normal one with saved progress.

The cross-language tests use a disposable store and include an abrupt coordinator kill, cleanup and resume. Run them from the repository root.

```sh
QUANTA_LAB_TEST_PYTHON="$PWD/prototypes/quanta-lab/python/.venv/bin/python" \
  cargo +stable test --manifest-path prototypes/quanta-lab/src-tauri/Cargo.toml \
  --locked --offline workers::tests -- --ignored --nocapture
```

## Production experiment queue

Results stores each submitted configuration in the private catalog before dispatch. Up to two independent slots claim queued requests from oldest to newest. Each owns a worker process and cancellation marker. Completion order follows worker progress. The queue holds up to sixteen queued, running or cancelling experiments and shows the most recent fifty jobs and their result IDs. A queued request can be cancelled directly, and a running request cooperatively checks its cancellation marker. The single owner lock prevents a second desktop from dispatching the same profile’s jobs. On reopen, waiting requests remain queued and previously running requests are recorded as interrupted.

### Resource budgets

The profile stores one or two worker slots. Reducing slots lets already running jobs finish and prevents new dispatch until capacity is available. Each queued request retains its wall-time budget of 1–3600 seconds and its Linux address-space limit of 256–16384 MiB. Defaults are 900 seconds and 4096 MiB. The address-space limit applies before exec and is inherited by subprocesses. The supervisor polls deadlines every 60 milliseconds and kills and reaps a worker still running after its deadline, recording the reason in the queue. A parent-death signal also protects shutdown of orphaned experiment workers.

### Progress and intermediate results

A running worker updates its private progress snapshot when it prepares input, replays bars, calculates analytics and saves the result. Replay reports processed and total candle counts every 256 marks and at the end of the run, along with settled fills, the last marked equity and its UTC timestamp. The host reads bounded snapshots separately for each active worker. The progress strip reflects the current phase and uses processed candles for replay completion. The final result continues to publish through the verified artifact store.

### Cancellation and publication checkpoints

A queued request cancels directly. A running experiment receives its cooperative cancellation marker. After five seconds of grace, the supervisor can kill and reap a worker that is still running. A completed replay is checkpointed and synced in its job’s private directory before the final artifact link. Cancellation before that link leaves the provisional result available for retry. A retry is a fresh FIFO request recording the original job ID. It reuses a checksum-verified publication candidate only when the engine fingerprint, configuration and pinned dataset match. A retry of interrupted earlier work begins from the immutable inputs.

### Batch backtesting

Select two to sixteen pinned dataset versions in Results to reuse the current strategy, settlement settings, engine and worker budget. The queue validates distinct dataset IDs and checks available capacity before committing the batch and its individual requests in one transaction. A fast batch checks each dataset before submitting any jobs. Each request is dispatched in the recorded dataset order, and results, cancellation and retries remain individually traceable under the batch ID.

### Parameter search submissions

An exhaustive grid or a seeded random search uses the current pinned dataset and configuration. Each selected candidate becomes an independent experiment job. The catalog records the shared search-space identity and declaration, the method and the seed for random search. The submission commits as one transaction if every selected trial fits within the available queue capacity. Retry preserves the original trial configuration and search group.

An Optuna submission reserves all trial slots in the same transaction. The queue dispatches one original trial per study at a time and can dispatch unrelated jobs in its other slot. Before launching a later replay, the queue records the chosen parameters and configuration. A queued slot can be cancelled before selection. The remaining slots use completed original trials in order, including after a profile reopen. Explicit retries retain their source result lineage. Only original trials contribute to study feedback. Candidate planning runs outside the queue mutex and has a ten-second process deadline.

A multi-objective Optuna job retains net return and maximum drawdown from the same published replay. Undefined metrics remain empty. The planner retains the candidate as evaluated and uses only complete vectors as feedback.

Pareto analysis reads the selected study from the catalog, even when its original trial rows have left the latest-fifty queue view. Comparisons use completed original trials with both stored observations. The catalog indexes jobs by batch and trial ID.

For worst-third studies, the worker derives the score from the published replay’s chronological equity marks. The catalog records the window policy and the observed score when defined. Candidate selection uses that saved score.

The native search command verifies the selected dataset manifest and checks any chronological partition role before passing the configuration to a search planner. Fixed backtests remain available on validation and test versions.

A walk-forward submission occupies one experiment job and uses the saved wall and memory budgets for all its replays. It emits replay counts as progress and publishes a content-addressed report after all folds complete. Each replay result is saved independently. Retrying uses the same request and recomputes the walk; ordinary replay checkpoints apply to standalone backtests.

A component-ablation study runs both replays within one experiment job’s wall and memory budgets. It publishes each replay using the standard contract, then saves a checksum-addressed report with both result IDs and the fixed component output.

An execution-cost study runs its baseline and stress scenarios under one experiment job’s saved resource budget. It saves each replay and publishes the scenario report after the replays complete.

Lineage reads saved job IDs independently of the latest-fifty queue view. It records retry ancestors and direct retries from a single catalog snapshot, with bounded result lists. Artifact checks run separately from queue scheduling.

Catalog version 14 stores named configuration snapshots with resource budgets and source job IDs. Rerunning a template admits a new job through the normal capacity check and records its template ID. An optional dataset override applies only to the new job.

Catalog version 15 records recovery outcomes. Startup requeues original Optuna slots interrupted during planning before candidate parameters were saved. Other running jobs become Interrupted. Recovery admits a new linked job, preserves any template reference and blocks a duplicate in-flight recovery of the same source. A successful run records publication from a compatible checkpoint or a fresh replay.

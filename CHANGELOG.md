# Changelog

## P7-18 Component behaviour visualisations — 8 December 2026

- Expanded Strategy Studio’s signal preview with aligned input and output tracks, a shared observation cursor and markers for unavailable or late output.

## P7-17 Simultaneous indicator comparisons — 8 December 2026

- Added a second calculation and period to the Market Explorer indicator playground. The chart and cursor compare both values on the same candle, and chart presets retain both settings.

## P7-16 Expanded indicator playground — 8 December 2026

- Added upper and lower Bollinger bands to the Market Explorer indicator picker, using the same fixed-point calculation as Strategy Studio.

## P7-15 Deterministic scenario seeds — 8 December 2026

- Added a Market Explorer action that regenerates a published synthetic scenario from its recorded seed and parameters and checks that the dataset identity matches.

## P7-14 Compound synthetic market regimes — 8 December 2026

- Added synthetic scenarios with two to eight successive regimes, each with its own length, trend, volatility and optional missing minutes before it.

## P7-13 Synthetic scenario templates — 8 December 2026

- Added editable Quiet range, Steady rise and Volatile decline templates. Generated datasets and exported reports retain the template identity, version and actual settings.

## P7-12 Synthetic market generation — 8 December 2026

- Added configurable, seeded one-minute synthetic spot scenarios to Market Explorer. Generated inputs are pinned and labeled in the library, replay, backtest results and report exports.

## P7-11 Manual versus strategy replay — 8 December 2026

- Added side-by-side comparisons of saved manual and strategy accounts at the same observed market event, with both order ledgers available for inspection.

## P7-10 Historical Replay branching — 8 December 2026

- Added named branches from saved replay checkpoints. Each branch keeps its source link and can take a different path without changing the original checkpoint.

## P7-09 Saved Historical Replay sessions — 8 December 2026

- Added named local replay checkpoints. Reopen a saved session after restarting Quanta to reconstruct the verified replay at its saved position.

## P7-08 Historical Replay inspectors — 8 December 2026

- Added position details and per-order inspection, including the observed mark, cost basis, unrealized P&L, and exact settlement details.

## P7-07 Historical Replay breakpoints — 8 December 2026

- Added playback breakpoints for a chosen event number, the next open or available close, and the next strategy signal.

## P7-06 Historical Replay stepping — 8 December 2026

- Added **Next signal** to paused strategy replay. It stops at the first new buy or sell decision so the triggering close and any pending order can be inspected before the next open.

## P7-05 Strategy execution in Historical Replay — 8 December 2026

- Added Buy and hold and pinned published structured strategies to Historical Replay. The strategy account shows decisions, simulated fills and balances as events are revealed.

## P7-04 Manual simulated trading — 8 December 2026

- Added long-only market orders to Historical Replay with next-observed-open settlement, a simulated balance and position, and a ledger of fills, rejections and cancellations. Restarting the window resets the account.

## P7-03 Replay visibility boundary — 8 December 2026

- Added a candle chart restricted to completed candles revealed by the native replay cursor. The chart clears on restart, and replay reports observed counts only.
- Aligned the README, roadmap and fresh-session handoff with the verified Phase 7 checkpoint.

## P7-02 Playback controls and simulation clock — 7 December 2026

- Added play, pause, resume and four playback speeds to Historical Replay. The simulation clock advances from native elapsed time and preserves market event order.

## P7-01 Interactive historical replay runtime — 7 December 2026

- Added a Research document that steps through market opens and available candle closes from a pinned dataset.

## P6-28 Interrupted-job recovery — 7 December 2026

- Added explicit recovery of interrupted runs with checkpoint or replay provenance, and safe requeueing of study slots interrupted before candidate selection.

## P6-27 Optimisation visualisations — 7 December 2026

- Added an interactive Pareto plot, return history in original trial order and parameter heatmaps with fixed controls and replay links.

## P6-26 Research Command Centre — 7 December 2026

- Added a Review document with live experiment counts, queue controls, templates, lineage and links that open the selected replay in Results.

## P6-25 Reusable experiment templates — 7 December 2026

- Added named templates for saved backtests and studies, preserving original settings and budgets and linking new jobs to their template.

## P6-24 Experiment lineage — 7 December 2026

- Added a saved-job view of retry relationships, study context, pinned dataset and strategy provenance, and result artifact links.

## P6-23 Execution-cost sensitivity — 7 December 2026

- Added controlled fee and slippage shocks with standalone and combined settings, execution-cost attribution and linked replay outcomes.

## P6-22 Component ablation studies — 7 December 2026

- Added paired replays for a structured strategy with one boolean component fixed to true or false, with linked outcomes and metric changes.

## P6-21 Parameter sensitivity analysis — 7 December 2026

- Added matched comparisons of neighboring observed parameter values, with return changes and links to each contributing replay.

## P6-20 Statistical uncertainty analysis — 7 December 2026

- Added empirical return and drawdown percentiles and a Wilson interval for Monte Carlo error in the simulated loss rate.

## P6-19 Monte Carlo resampling — 7 December 2026

- Added reproducible simulations that compound sampled blocks of historical equity returns and save each path’s return and maximum drawdown.

## P6-18 Walk-forward validation — 7 December 2026

- Added rolling training searches with later held-out replays and a saved fold report linking to each run.

## P6-17 Chronological dataset partitions — 7 December 2026

- Added immutable train, validation and test partitions with UTC boundaries and source lineage. Results keeps held-out partitions available for fixed replays.

## P6-16 Robustness-first objectives — 7 December 2026

- Added worst-third return as an Optuna objective, so a strong full-run return can be evaluated alongside its weakest chronological window.

## P6-15 Pareto analysis — 7 December 2026

- Added a study view that identifies nondominated return-and-drawdown candidates, preserves ties and opens the saved replay for each trial.

## P6-14 Multi-objective optimisation — 7 December 2026

- Added an Optuna study mode that maximizes net return and minimizes maximum drawdown on the pinned dataset. Results shows both observed metrics beside the corresponding trial.

## P6-13 Optuna intelligent search — 7 December 2026

- Added a seeded Optuna search for net return, with serial feedback, exact candidate settings and links to completed replays.

## P6-12 Seeded random search — 7 December 2026

- Added bounded random sampling without replacement, with a saved seed and exact candidate provenance.

## P6-11 Exhaustive grid search — 7 December 2026

- Added atomic dispatch of every eligible grid candidate with its explicit parameters and shared search-space identity.

## P6-10 Parameter constraints and search spaces — 7 December 2026

- Added finite integer parameter domains, exact relational constraints and a candidate count preview.

## P6-09 Batch backtesting — 7 December 2026

- Added atomic batch admission for a shared simulation configuration across two to sixteen pinned datasets.

## P6-08 Cancellation and checkpointing — 7 December 2026

- Added bounded cancellation, traceable retries and checksum-verified checkpoints for completed replays awaiting publication.

## P6-07 Progress and intermediate results — 7 December 2026

- Added per-worker phase, replay progress, settled fill count and intermediate marked equity in the experiment queue.

## P6-06 Resource budgets and concurrency limits — 7 December 2026

- Added persistent worker slots and per-request wall-time and Linux address-space budgets.

## P6-05 Parallel research workers — 7 December 2026

- Enabled two independent experiment workers with FIFO dispatch, individual cancellation and isolated outcomes.

## P6-04 Experiment queue — 7 December 2026

- Added persistent FIFO backtest requests, individual cancellation and saved Results links.

## P6-03 Cross-engine equivalence — 7 December 2026

- Added exact fast and event-driven parity checks for graph strategies, sizing, protective exits, terminal orders and saved artifacts.

## P6-02 Engine compatibility detection — 7 December 2026

- Added fast-engine preflight with specific compatibility reasons and an explicit reference-engine choice.

## P6-01 Production fast research engine — 7 December 2026

- Added selectable fast contiguous spot replay with a rolling SMA and the production ledger and analytics.

## P5-24 Research report exports — 7 December 2026

- Added a versioned research manifest and portable metrics CSV with pinned inputs, registry definitions and evidence references.
- Completed the Analytics Studio exit gate and opened Experiment Lab.

## P5-23 Historical chart links — 7 December 2026

- Added price-chart markers for settled trade entries, exits and the deepest drawdown trough on the original pinned dataset.

## P5-22 Metric definitions and contextual help — 7 December 2026

- Added definitions from the saved result’s registry with direct links for net return and maximum drawdown.

## P5-21 Deterministic research observations — 7 December 2026

- Added offline observations for order rejections, open drawdowns, concentration in the largest winner and underperformance against buy and hold.

## P5-20 Multi-experiment comparison — 7 December 2026

- Added side-by-side comparison of up to four checksum-verified saved results, including differences in their input conditions.

## P5-19 Virtualised trade tables — 7 December 2026

- Added a scrollable closed-trade table that renders a bounded window and restores its position after inspecting fills.

## P5-18 Analytical charts — 7 December 2026

- Added linked equity and drawdown panes with zoom, crosshair inspection and a keyboard-operable mark selector.

## P5-17 Interactive trade inspector — 7 December 2026

- Added an interactive closed-trade list, linked fill details and trade selection in the Docked Inspector.

## P5-16 Benchmark comparison — 7 December 2026

- Added side-by-side strategy and buy-and-hold equity, P&L, return, drawdown, fills and fees, plus excess performance and the benchmark entry outcome.

## P5-15 Signal and rejection diagnostics — 7 December 2026

- Added action and order outcome counts with clickable reason filters for rejected, cancelled and no-order decisions.

## P5-14 Profit concentration — 7 December 2026

- Added the share of positive closed-trade P&L from the largest winner, top five winners and top tenth, with the five leading trades and their exit order IDs.

## P5-13 Performance by regime — 7 December 2026

- Added bar returns and closed-trade results by the trend and volatility known at the start of the interval or trade.

## P5-12 Market regime classification — 7 December 2026

- Added causal trend and volatility classifications, warm-up coverage and a saved classification trace for each fresh market close.

## P5-11 Exposure analysis — 7 December 2026

- Added time in market, invested duration and mean and peak marked exposure to Results.

## P5-10 Execution cost attribution — 7 December 2026

- Added quote fees and measured slippage by side, total execution cost and costs for recent fills.

## P5-09 Winning and losing streaks — 7 December 2026

- Added longest winning and losing streaks and the latest completed streak, using net trade outcomes.

## P5-08 Trade excursions — 7 December 2026

- Added maximum favourable and adverse excursions from settled fills and available close marks, with a separate open-position observation.

## P5-07 Holding-period analysis — 7 December 2026

- Added mean, median and range for completed holding periods plus the observed age of an open position.

## P5-06 Trade expectancy and statistics — 7 December 2026

- Added fee-inclusive statistics for completed positions, with underlying order IDs and an open-position indicator.

## P5-05 Return distributions — 7 December 2026

- Added return quartiles, sign counts and an interactive histogram to saved results and Results.

## P5-04 Drawdown analysis — 7 December 2026

- Added drawdown peaks, troughs, recovery times, duration and open episodes to saved results and the Results view.

## P5-03 Risk-adjusted performance — 7 December 2026

- Added annualized volatility, Sharpe, Sortino and eligible return counts to the registry and Results.

## P5-02 Profitability analysis — 7 December 2026

- Added exact net, realized and unrealized P&L and the quote asset to newly replayed Results.

## P5-01 Metric calculation registry — 7 December 2026

- Added versioned calculation definitions for final equity, fills, fees, net return and maximum drawdown.

## v0.4 Strategy workstation — 7 December 2026

- Added five versioned templates and editing from detached copies, with template origin retained through publishing. Verified the Phase 4 Strategy Studio workflow and reproducible replay.

## P4-26 Strategy verification — 7 December 2026

- Run a Studio preflight for graph dependencies and warm-up or Python callback, source approval and isolation readiness.

## P4-25 Signal outcome inspection — 7 December 2026

- Inspect saved replay decisions, filter their recorded order outcomes and view the decision and settlement details in the Inspector.

## P4-24 Interactive signal previews — 7 December 2026

- Preview a selected built-in component's output and inputs on a historical dataset with an interactive timeline and exact values.

## P4-23 Universal Inspector — 7 December 2026

- Use the docked Inspector to see the active document's selected dataset, strategy component or verified result.

## P4-22 Component explanations — 7 December 2026

- Show selected components' calculations, limitations and examples in Strategy Studio and allow versioned explanations in Python component manifests.

## P4-21 Strategy creation wizard — 7 December 2026

- Added an optional wizard to configure and review new structured and Python drafts before opening them in Studio.

## P4-20 Strategy branches and lineage — 7 December 2026

- Branch or continue published strategies in Studio and inspect their verified revision ancestry.

## P4-19 Component versions — 7 December 2026

- Publish immutable Python component versions and use exact pinned declarations from Rules or Graph.

## P4-18 Strategy drafts and revisions — 7 December 2026

- Store editable structured and Python drafts in the private library. Publish immutable validated revisions and select them in Results for pinned replay.

## P4-17 External Python editor — 7 December 2026

- Added a Neovim round trip for the Python draft with conflict resolution and disposable native sessions.

## P4-16 Monaco source editor — 7 December 2026

- Added a Python source tab with syntax highlighting, local draft saving, native syntax diagnostics and source and dependency hashes.

## P4-15 Approved Python isolation — 7 December 2026

- Added private source approval and revocation and a bounded Linux sandbox for both custom Python strategy interfaces.

## P4-14 Programmatic Python strategies — 7 December 2026

- Added programmatic strategy declarations with parameter discovery, pinned revisions, bounded historical candle grants and typed simulated order intents.

## P4-13 Custom Python components — 7 December 2026

- Compile structured graphs with typed, versioned Python component declarations and pinned source and dependency identities.
- Discover custom component metadata through the Studio bridge. Reference execution requires the approved isolation boundary.

## P4-10–P4-12 Strategy Studio editors — 7 December 2026

- Added rule editing, a visual component graph and shared input editing with production compiler validation.
- Saved drafts can be selected in Results for a historical simulation.

## P4-09 Structured sizing and risk — 7 December 2026

- Run typed structured strategies through the production replay and settlement path. Support fixed base size or a close-priced cash budget with an optional base-size cap. Preserve next-open affordability checks.

## P4-08 Signal and filter components — 7 December 2026

- Compose inclusive threshold predicates with lagged extrema and the logical component library to express breakout and filter rules.

## P4-07 Additional rolling indicators — 7 December 2026

- Register rolling extrema and lag with bounded periods and reset their state on unknown inputs.

## P4-06 Reusable composite components — 7 December 2026

- Expand explicitly bound reusable subgraphs into validated namespaced nodes before computing the strategy revision.

## P4-05 Logical condition groups — 7 December 2026

- Support nested AND, OR and NOT predicate nodes with explicit unknown propagation during warm-up.

## P4-04 Component parameter validation — 7 December 2026

- Require explicit parameter types and version-specific fields; accept bounded signed integers and positive bounded periods.

## P4-03 Typed component ports — 7 December 2026

- Resolve each reference against a declared numeric or boolean output type before constructing a deterministic acyclic execution plan.

## P4-02 Component registration and discovery — 7 December 2026

- Discover registered trusted built-ins from the compiler catalog; keep imported executable extensions outside this path.

## P4-01 Canonical structured strategies — 7 December 2026

- Promote the validated v1 structured strategy contract with stable IDs, component versions, typed references, allocation and entry/exit roots.

## v0.3 Research workstation — 7 December 2026

- Verified the native configure, run, reopen and reproduce workflow for historical spot simulation.

## P3-27 Independent financial reference tests — 7 December 2026

- Check simulated outcomes against both hand-calculated fixture ledgers and independently reconciled public-data fills.

## P3-26 Experiment reproducibility — 7 December 2026

- Persist the canonical candle checksum, pinned dataset ID, engine source fingerprint, configuration, policy version and benchmark with each result.

## P3-25 Buy-and-hold benchmark — 7 December 2026

- Enter the passive benchmark after the first known close at the same next-open eligibility, fee, rounding and slippage settings as the active strategy.

## P3-24 Initial results dashboard — 7 December 2026

- Verify result artifacts before showing metrics, configuration and recent fills. Retain the last viewed result ID locally for reopen.

## P3-23 Backtest configuration interface — 7 December 2026

- Use explicit dataset, initial cash, fee and slippage inputs and share worker supervision and cancellation mechanics with historical downloads.

## P3-22 Strategy configuration interface — 7 December 2026

- Configure the first trusted strategy in the Results workspace with an explicit mean period.

## P3-21 Result artifact persistence — 7 December 2026

- Serialize results deterministically into private staged files, fsync, publish create-only under the content hash and verify bytes at reopen.

## P3-20 Backtesting worker — 7 December 2026

- Run trusted configured experiments in a dedicated Python process and inspect cancellation before replay events and publication.

## P3-19 Experiment configurations — 7 December 2026

- Save explicit simulation inputs in a frozen configuration and carry them in each versioned replay result.

## P3-18 Performance metrics — 7 December 2026

- Report exact rational net return and peak-to-trough drawdown from close valuations including initial capital; ratios are undefined for zero starting capital.

## P3-17 Trade history — 7 December 2026

- Retain chronological fill records with side, quantity, reference price, execution price, gross, fee, slippage and realized contribution.

## P3-16 Decision tracing — 7 December 2026

- Record the trigger open, availability, reason, action and related order for each replay decision.

## P3-15 Protective exit policies — 7 December 2026

- Optional stop and target thresholds use average cost basis, evaluate available OHLC and submit for next-open execution. Give the stop priority on ambiguous bars.

## P3-14 Equity tracking — 7 December 2026

- Mark spot inventory conservatively in quote atoms and expose realized and unrealized components separately.

## P3-13 Basic risk management — 7 December 2026

- Reject simulated purchases exceeding the configured maximum base position before settlement.

## P3-12 Position management — 7 December 2026

- Use proportional average basis and release residual quote atoms on full liquidation.

## P3-11 Cash and asset accounting — 7 December 2026

- Book gross and fees once in the spot account and reject overspending and short sales.

## P3-10 Price and quantity rounding — 7 December 2026

- Use exact rational arithmetic, round quantities down to instrument steps, buy prices up and sell prices down to ticks.

## P3-09 Fees and slippage — 7 December 2026

- Apply adverse slippage to the reference open and round fees upward in quote atoms.

## P3-08 Execution timing — 7 December 2026

- Derive the eligible open from the signal candle’s exclusive close. Cancel unfillable pending orders with an explicit reason.

## P3-07 Market order execution — 7 December 2026

- Fill simulated market intents once at an eligible observed open.

## P3-06 Simulated order lifecycle — 7 December 2026

- Keep one pending simulated market order and immutable terminal records. Require reasons for cancellations and rejections.

## P3-05 Strategy evaluation — 7 December 2026

- Provide a deterministic trusted long-only close-versus-SMA strategy. Evaluate only the latest known market bar; abstain during warm-up, equality, stale triggers and incompatible portfolio states.

## P3-04 Indicator warm-up — 7 December 2026

- Evaluate indicator windows ending at the triggering candle using only known contiguous closes; return no value until the declared period is available.

## P3-03 Chronological market access — 7 December 2026

- Read verified version events in availability order. Bound lookback at 512 closes and order the visible observations by market open time.

## P3-02 Strategy runtime interface — 7 December 2026

- Provide trusted strategies with a close event, historical closes and immutable spot balances. Accept one market intent or abstention per evaluation.

## P3-01 Simulation clock and events — 7 December 2026

- Model the open price at the candle open and expose the full immutable record only at its availability time. Prioritize close events before same-time open events.

## v0.2 Market workstation — 7 December 2026

- Closed the Market Explorer gate with live archive reconciliation, offline version reopen, native charts, quality inspection and saved chart settings.

## P2-21 Saved chart settings — 7 December 2026

- Market Explorer saves per-version chart configurations and three reusable template slots.

## P2-20 Dataset quality inspector — 7 December 2026

- Market Explorer displays the pinned version’s source-row findings and UTC gap intervals.

## P2-19 Indicator playground — 7 December 2026

- Market Explorer lets the user select a rolling mean or closing-price extreme and change its period.

## P2-17 Volume and indicator overlays — 7 December 2026

- Historical charts show an optional volume pane and a rolling mean with warm-up from preceding pages.

## P2-18 Basic indicator calculations — 7 December 2026

- Rolling close-price means and extrema retain the latest availability of each contributing window.

## P2-16 Chart navigation and crosshairs — 7 December 2026

- Older and Newer page the verified history and the crosshair displays exact source values.

## P2-15 Historical price chart — 7 December 2026

- Market Explorer renders bounded price charts from verified Parquet versions.

## P2-14 Desktop download manager — 7 December 2026

- Market Explorer can download or extend BTCUSDT minute history, show job state, cancel acquisition and refresh the library.

## P2-13 Desktop dataset library — 7 December 2026

- Market Explorer lists local dataset versions and verifies the selected manifest and artifact before opening.

## P2-12 Local market imports — 7 December 2026

- CSV and Parquet OHLCV imports publish verified versions with source-byte provenance and row quality.

## P2-05 Incremental dataset updates — 7 December 2026

- Public history extensions fetch the suffix and publish a child version with the parent prefix intact.

## P2-04 Paginated historical downloads — 7 December 2026

- Paginated downloads publish one validated immutable version after all requested pages complete.

## P2-11 Dataset fingerprints and versioning — 7 December 2026

- Dataset versions retain canonical candle fingerprints, acquisition metadata, source quality and parent identity.

## P2-10 Parquet candle storage — 7 December 2026

- Parquet storage preserves exact candle values, series metadata and chronology across offline reopen.

## P2-09 Timeframe resampling — 7 December 2026

- UTC resampling returns fully observed OHLCV buckets and propagates the latest source availability.

## P2-08 Timestamp and candle normalisation — 7 December 2026

- Normalisation preserves delayed availability and emits sorted completed candles with source quality findings.

## P2-07 Sequence quality validation — 7 December 2026

- Sequence audits report duplicate, out-of-order, invalid and incomplete rows and internal gaps.

## P2-06 Binance rate limits and retries — 7 December 2026

- Bounded transient retries now cover instrument metadata, server time and candle reads. Rate-limit cooldowns apply across Binance reads in the same research process.

## P2-03 Binance public spot adapter — 7 December 2026

- Added bounded BTC/USDT one-minute history reads and verified 1,000 candles against the Binance daily archive.

## P2-02 historical data provider interface — 7 December 2026

- Added bounded historical spot candle reads to the Python research package. Consumers can specify when a candle must have been available and receive validated v1 metadata and candles.

## P2-01 market-data contract — 7 December 2026

- Added a versioned spot instrument and OHLCV schema with exact decimal values, UTC availability and source snapshot provenance.
- Verified shared fixture outcomes and canonical round trips in TypeScript, Rust and Python.

## Phase 2 Market Explorer kickoff — 7 December 2026

- Opened v0.2 with task dependencies, the P2-01 spot market-data contract plan and the production exit criteria.
- Rechecked the Foundation baseline with 63 offline tests and the native Sway regression.

## v0.1 Foundation — 7 December 2026

- Added a frozen offline foundation regression command and an optional headless Sway integration run for workspace, Python jobs and GLM-5.3 mentor restore.
- Completed the persistent workspace, managed Python bridge, local job queue, private catalog and optional GLM-5.3 mentor.
- Verified authenticated GLM-5.3 streaming and follow-up recall across a native desktop restart.

## Phase 1 conversation persistence — 7 December 2026

- Stored mentor turns, selected context and the routing ID in the private SQLite catalog, with interrupted-response recovery.

## Phase 1 trading mentor — 7 December 2026

- Added Trading Mentor with the selected GLM-5.3 model, explicit sending and synthetic context selection, plain-text streaming and Stop.

## Phase 1 opencode go provider adapter — 7 December 2026

- Added the native OpenCode Go adapter with protected key files, explicit model discovery, streamed text and cancellation.

## Phase 1 basic job scheduling — 7 December 2026

- Added a local sample job queue with two Python worker slots, cancellation, durable results and interrupted-state recovery.

## Phase 1 global error recovery — 7 December 2026

- Added a dismissible global failure notice, a workspace recovery boundary and optional safe diagnostic IDs.

## Phase 1 application logging and diagnostics — 7 December 2026

- Added a private application journal and Diagnostics entries with event IDs and recovery messages for catalog and Python failures.

## Phase 1 sqlite catalog and migrations — 7 December 2026

- Opened a private SQLite catalog on desktop startup and added transactional migrations, verified backup copies and catalog status in Diagnostics.

## Phase 1 typed local communication — 7 December 2026

- Connected the supervised Python coordinator over framed, versioned pipes and displayed v1 negotiation status in Diagnostics.

## Phase 1 python process management — 7 December 2026

- Added a managed Python coordinator and a desktop Diagnostics panel for readiness, startup failures and manual restart.

## Phase 1 command palette and shortcuts — 7 December 2026

- Added a searchable command palette with Ctrl+K, arrow keys, Enter and Escape for workspace, document and settings actions.

## Phase 1 appearance settings — 7 December 2026

- Added local settings for Nord Research and Nord Research Light, with Comfortable and Compact density.
- Applied appearance changes immediately, added reset and storage failure feedback, and verified that the native window restores saved preferences after restart.

## Phase 1 dockable panels — 7 December 2026

- Integrated Dockview for the Explorer, Documents and Inspector panes. Workspaces remember independent layouts.
- Added keyboard-accessible pane selection, maximise, restore and reset actions. Invalid layouts recover to a default and report the fallback.

## Phase 1 workspace navigation — 7 December 2026

- Added the Research and Review workspace selector, Explorer, document tabs and Inspector.
- Stored open documents and active selections locally under stable workspace, document and panel IDs.

## Phase 1 production desktop shell — 7 December 2026

- Added the native Quanta window with embedded React assets, a workspace landmark and an About disclosure.
- Verified Wayland launch, keyboard access, narrow-window layout and clean close on Arch with headless Sway.

## Phase 1 shared UI controls — 7 December 2026

- Added token-styled React buttons, labelled text and checkbox fields, status messages and panels.
- Verified keyboard navigation, focus rings and busy, disabled, invalid and checked states in WebKitGTK on Sway.

## Phase 1 Nord Research tokens — 7 December 2026

- Added the desktop theme stylesheet for surfaces, text, chart colours, focus, spacing, density and motion.
- Verified the token fixture in WebKitGTK and Chromium, including reduced motion in Chromium.

## Phase 1 shared contracts — 7 December 2026

- Added a production v1 message schema with typed validation for handshake, cancellation, errors and progress in TypeScript, Rust and Python.
- Verified all three implementations against the same acceptance, rejection and round-trip fixtures.

## Phase 1 dependency management — 7 December 2026

- Committed the production pnpm, Cargo and uv lockfiles and declared the toolchain requirements.
- Documented locked setup and dependency updates, and filled in the dependencies, states and acceptance checks for all 20 Phase 1 tasks.

## Phase 1 production monorepo — 7 December 2026

- Established private production workspace members for the desktop and shared contracts, a native Rust host crate and a Python research package.
- Kept Quanta Lab on its own pnpm workspace and verified the production scaffold and 68 Lab and reference tests from a clean export.

## Phase 0 closeout and Phase 1 kickoff — 7 December 2026

- Recorded the owner-approved P0-14 gate deferral and preserved the paused investigation's partial evidence.
- Closed Phase 0 on the verified P0-01 through P0-13 evidence and opened Phase 1 with the P1-01 production monorepo layout review and acceptance checks.

## Phase 0 OpenCode Go runtime — 7 December 2026

- Added a private, optional OpenCode Go adapter and conversation panel to Quanta Lab Diagnostics.
- Verified native public model discovery and mocked streaming, cancellation, scoped retry, structured output and transcript restore.
- Verified authenticated two-turn streaming on Iceman Contributor Free while the rolling allowance was rate-limited. Go requests now carry a stable routing ID and accept empty tool fields on text streams.

## Phase 0 strategy contracts and fast feasibility — 7 December 2026

- Added a versioned strategy graph contract, fixed entry size, SMA, EMA, RSI, threshold and crossover evaluation, and a trusted reference-only Python fixture component.
- Added a bounded batch evaluator for contiguous spot candles and verified exact parity against the reference simulator on the pinned market history and scaled synthetic fixtures.

## Phase 0 reference spot simulator — 7 December 2026

- Added a headless BTC/USDT reference simulation with next-open fills, explicit fees and slippage, long-only accounting, and deterministic order and equity traces.
- Verified independent accounting fixtures and replayed the catalogued P0-10 data with networking disabled.

## Phase 0 historical spot data — 7 December 2026

- Added a checksum-verified Binance public spot archive importer for Quanta Lab.
- Preserved prior dataset IDs during incremental import and reopened the latest snapshot in the existing candlestick, BTC volume and drawdown charts.
- Verified native chart paging after a network-isolated restart.

## Phase 0 storage and reproducibility — 7 December 2026

- Added a headless Quanta Lab probe for SQLite catalog migrations, immutable Parquet and DuckDB reads.
- Verified concurrent reads, separate-directory restore and recovery from process kills before and after publication.
- Reopened and replayed synthetic inputs and results by identity at 10,000 and 1,000,000 candles.

## Phase 0 worker lifecycle — 7 December 2026

- Added a two-slot FIFO worker queue over framed Python subprocess streams.
- Added Diagnostics controls for synthetic jobs, progress, cancellation and checkpoint resume.
- Verified resource ceilings, sibling survival, coordinator interruption and persistent artifact recovery.

## Phase 0 local IPC — 7 December 2026

- Added a versioned Rust/Python IPC probe over subprocess streams and a private Unix socket.
- Verified typed messages, negotiation, progress, cancellation, streaming, failure handling and a hashed artifact reference.
- Added an IPC comparison to Diagnostics and selected subprocess streams for the desktop-owned coordinator.

## Phase 0 Python runtime lifecycle — 7 December 2026

- Added startup, bounded shutdown and restart for one pinned Python coordinator probe.
- Added runtime status and a restart control to Diagnostics.
- Verified native failure and recovery cases and documented the uv development workflow and a relocated Linux runtime prefix.

## Phase 0 editor and research canvas validation — 7 December 2026

- Added a React Flow strategy editor with versioned graph JSON, local restore, shared fixture selection and 3- and 400-node layouts.
- Added linked chart, note, table and experiment cards to the research canvas prototype.
- Bundled Monaco’s worker for the Tauri webview and connected a disposable Python scratchpad to Neovim through a main-window-only host command.
- Recorded the native Sway editor checks, CSP findings and graph timings.

## Development handoff — 7 December 2026

- Recorded the verified P0-01 through P0-04 checkpoint, known limits, build and test evidence, and P0-05 as the next task.
- Updated the repository workflow for direct Codex execution and publication of verified checkpoints to GitHub `main`. Paused further P0-14 delegation checks.

## Phase 0 chart validation — 7 December 2026

- Added linked Lightweight Charts and ECharts views with candles, an EMA overlay, markers, volume and drawdown.
- Measured bounded rendering on four synthetic fixtures up to one million observations and documented frame timing and memory limits.

## Phase 0 dockable workspace — 7 December 2026

- Added a Dockview workspace with the existing Diagnostics view and automatic, versioned layout saving and recovery.
- Verified pointer docking, pane resizing, maximisation, restart restoration and corrupt-layout recovery on Sway.
- Added a native Inspector window that shares a Rust-owned selection with the workspace and returns to its reserved panel.

## Phase 0 Sway interactions — 7 December 2026

- Added the React and TypeScript validation screen, a pnpm lockfile and the embedded Vite build for Quanta Lab.
- Verified focus, keyboard and pointer input, resize, fullscreen, clipboard, file selection and output scaling on Sway.
- Added explicit native fullscreen controls and updated the WebKitGTK device pixel ratio when the display scale changes without a viewport resize.

## Phase 0 first launch — 7 December 2026

- Initialised local Git and committed the documentation baseline.
- Added a locked Tauri/Rust build of the minimal Quanta Lab window and verified two native launches on Arch/Sway.
- Recorded the target toolchain, build and launch commands, and OpenCode delegation smoke evidence.

## Documentation baseline — 7 December 2026

- Prepared the Quanta product specification, technical architecture and simulation contracts, interface design, AI and delegation rules, development roadmap, and Phase 0 validation plan.
- Recorded the owner's local Git and OpenCode configuration requirements.
- Added a Codex bootstrap, project status and task tracker, and empty validation evidence templates.

Application development and target-machine validation start in Phase 0.

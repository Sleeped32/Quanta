# Quanta tasks

Use the [roadmap](docs/ROADMAP.md) and [implementation backlog](docs/IMPLEMENTATION-BACKLOG.md) for production milestones and the [validation plan](docs/validation/PLAN.md) for Phase 0. Keep IDs stable so evidence and handoffs can reference them.

## Phase 7 — Interactive laboratories

| ID | Task | State |
|---|---|---|
| P7-01 | Implement interactive historical replay runtime | Passed. [Evidence](docs/validation/PHASE-7.md#p7-01--interactive-historical-replay-runtime) |
| P7-02 | Implement playback controls and simulation clock | Passed. [Evidence](docs/validation/PHASE-7.md#p7-02--playback-controls-and-simulation-clock) |
| P7-03 | Implement future-data visibility restrictions | Passed. [Evidence](docs/validation/PHASE-7.md#p7-03--future-data-visibility-restrictions) |
| P7-04 | Implement manual simulated trading | Passed. [Evidence](docs/validation/PHASE-7.md#p7-04--manual-simulated-trading) |
| P7-05 | Implement strategy execution during replay | Passed. [Evidence](docs/validation/PHASE-7.md#p7-05--strategy-execution-during-replay) |
| P7-06 | Implement event and signal stepping | Passed. [Evidence](docs/validation/PHASE-7.md#p7-06--event-and-signal-stepping) |
| P7-07 | Implement breakpoints and conditional pauses | Passed. [Evidence](docs/validation/PHASE-7.md#p7-07--breakpoints-and-conditional-pauses) |
| P7-08 | Implement replay position and order inspectors | Passed. [Evidence](docs/validation/PHASE-7.md#p7-08--replay-position-and-order-inspectors) |
| P7-09 | Implement saved replay sessions | Passed. [Evidence](docs/validation/PHASE-7.md#p7-09--saved-replay-sessions) |
| P7-10 | Implement replay branching | Passed. [Evidence](docs/validation/PHASE-7.md#p7-10--replay-branching) |
| P7-11 | Implement manual versus automated comparisons | Passed. [Evidence](docs/validation/PHASE-7.md#p7-11--manual-versus-automated-comparisons) |
| P7-12 | Implement configurable synthetic market generation | Passed. [Evidence](docs/validation/PHASE-7.md#p7-12--configurable-synthetic-market-generation) |
| P7-13 | Implement scenario templates | Passed. [Evidence](docs/validation/PHASE-7.md#p7-13--scenario-templates) |
| P7-14 | Implement compound market scenarios | Passed. [Evidence](docs/validation/PHASE-7.md#p7-14--compound-market-regimes) |
| P7-15 | Implement deterministic scenario seeds | Passed. [Evidence](docs/validation/PHASE-7.md#p7-15--deterministic-scenario-seeds) |
| P7-16 | Expand indicator playground | Passed. [Evidence](docs/validation/PHASE-7.md#p7-16--expanded-indicator-playground) |
| P7-17 | Implement simultaneous indicator comparisons | Passed. [Evidence](docs/validation/PHASE-7.md#p7-17--simultaneous-indicator-comparisons) |
| P7-18 | Implement component behavioural visualisations | Passed. [Evidence](docs/validation/PHASE-7.md#p7-18--component-behaviour-visualisations) |
| P7-19 | Implement advanced strategy debugging | Ready |
| P7-20 | Implement temporary scratchpad workspaces | Planned |
| P7-21 | Implement scratchpad recovery | Planned |
| P7-22 | Implement promotion into permanent research objects | Planned |
| P7-23 | Link replay, strategy inspection and analytics | Planned |
| P7-24 | Implement market bookmarks and annotations | Planned |

## Phase 6 — Experiment Lab

| ID | Task | State |
|---|---|---|
| P6-01 | Implement production fast research engine | Passed. [Evidence](docs/validation/PHASE-6.md#p6-01--production-fast-research-engine) |
| P6-02 | Implement engine compatibility detection | Passed. [Evidence](docs/validation/PHASE-6.md#p6-02--engine-compatibility-detection) |
| P6-03 | Establish cross-engine equivalence tests | Passed. [Evidence](docs/validation/PHASE-6.md#p6-03--cross-engine-equivalence) |
| P6-04 | Implement experiment queue | Passed. [Evidence](docs/validation/PHASE-6.md#p6-04--experiment-queue) |
| P6-05 | Implement parallel research workers | Passed. [Evidence](docs/validation/PHASE-6.md#p6-05--parallel-research-workers) |
| P6-06 | Implement resource budgets and concurrency limits | Passed. [Evidence](docs/validation/PHASE-6.md#p6-06--resource-budgets-and-concurrency-limits) |
| P6-07 | Implement progress and intermediate results | Passed. [Evidence](docs/validation/PHASE-6.md#p6-07--progress-and-intermediate-results) |
| P6-08 | Implement cancellation and checkpointing | Passed. [Evidence](docs/validation/PHASE-6.md#p6-08--cancellation-and-checkpointing) |
| P6-09 | Implement batch backtesting | Passed. [Evidence](docs/validation/PHASE-6.md#p6-09--batch-backtesting) |
| P6-10 | Implement parameter constraints and search spaces | Passed. [Evidence](docs/validation/PHASE-6.md#p6-10--parameter-constraints-and-search-spaces) |
| P6-11 | Implement exhaustive grid search | Passed. [Evidence](docs/validation/PHASE-6.md#p6-11--exhaustive-grid-search) |
| P6-12 | Implement random search | Passed. [Evidence](docs/validation/PHASE-6.md#p6-12--seeded-random-search) |
| P6-13 | Integrate Optuna-based intelligent search | Passed. [Evidence](docs/validation/PHASE-6.md#p6-13--optuna-intelligent-search) |
| P6-14 | Implement multi-objective optimisation | Passed. [Evidence](docs/validation/PHASE-6.md#p6-14--multi-objective-optimisation) |
| P6-15 | Implement Pareto analysis | Passed. [Evidence](docs/validation/PHASE-6.md#p6-15--pareto-analysis) |
| P6-16 | Implement robustness-first objectives | Passed. [Evidence](docs/validation/PHASE-6.md#p6-16--robustness-first-objectives) |
| P6-17 | Implement chronological dataset partitions | Passed. [Evidence](docs/validation/PHASE-6.md#p6-17--chronological-dataset-partitions) |
| P6-18 | Implement walk-forward validation | Passed. [Evidence](docs/validation/PHASE-6.md#p6-18--walk-forward-validation) |
| P6-19 | Implement appropriate Monte Carlo and resampling methods | Passed. [Evidence](docs/validation/PHASE-6.md#p6-19--monte-carlo-resampling) |
| P6-20 | Implement statistical uncertainty analysis | Passed. [Evidence](docs/validation/PHASE-6.md#p6-20--statistical-uncertainty-analysis) |
| P6-21 | Implement parameter sensitivity analysis | Passed. [Evidence](docs/validation/PHASE-6.md#p6-21--parameter-sensitivity-analysis) |
| P6-22 | Implement component ablation studies | Passed. [Evidence](docs/validation/PHASE-6.md#p6-22--component-ablation-studies) |
| P6-23 | Implement execution-cost sensitivity | Passed. [Evidence](docs/validation/PHASE-6.md#p6-23--execution-cost-sensitivity) |
| P6-24 | Implement experiment lineage | Passed. [Evidence](docs/validation/PHASE-6.md#p6-24--experiment-lineage) |
| P6-25 | Implement reusable experiment templates | Passed. [Evidence](docs/validation/PHASE-6.md#p6-25--reusable-experiment-templates) |
| P6-26 | Build research command centre | Passed. [Evidence](docs/validation/PHASE-6.md#p6-26--research-command-centre) |
| P6-27 | Build optimisation visualisations | Passed. [Evidence](docs/validation/PHASE-6.md#p6-27--optimisation-visualisations) |
| P6-28 | Implement interrupted-job recovery | Passed. [Evidence](docs/validation/PHASE-6.md#p6-28--interrupted-job-recovery) |

## Phase 5 — Analytics Studio

| ID | Task | State |
|---|---|---|
| P5-01 | Establish metric calculation registry | Passed. [Evidence](docs/validation/PHASE-5.md#p5-01--metric-calculation-registry) |
| P5-02 | Implement return and profitability analysis | Passed. [Evidence](docs/validation/PHASE-5.md#p5-02--return-and-profitability-analysis) |
| P5-03 | Implement risk-adjusted performance metrics | Passed. [Evidence](docs/validation/PHASE-5.md#p5-03--risk-adjusted-performance-metrics) |
| P5-04 | Implement drawdown analysis | Passed. [Evidence](docs/validation/PHASE-5.md#p5-04--drawdown-analysis) |
| P5-05 | Implement return distributions | Passed. [Evidence](docs/validation/PHASE-5.md#p5-05--return-distributions) |
| P5-06 | Implement trade expectancy and statistics | Passed. [Evidence](docs/validation/PHASE-5.md#p5-06--trade-expectancy-and-statistics) |
| P5-07 | Implement holding-period analysis | Passed. [Evidence](docs/validation/PHASE-5.md#p5-07--holding-period-analysis) |
| P5-08 | Implement maximum favourable and adverse excursion | Passed. [Evidence](docs/validation/PHASE-5.md#p5-08--trade-excursions) |
| P5-09 | Implement losing and winning streak analysis | Passed. [Evidence](docs/validation/PHASE-5.md#p5-09--winning-and-losing-streaks) |
| P5-10 | Implement cost attribution | Passed. [Evidence](docs/validation/PHASE-5.md#p5-10--execution-cost-attribution) |
| P5-11 | Implement exposure analysis | Passed. [Evidence](docs/validation/PHASE-5.md#p5-11--exposure-analysis) |
| P5-12 | Implement market regime classification | Passed. [Evidence](docs/validation/PHASE-5.md#p5-12--market-regime-classification) |
| P5-13 | Implement regime performance analysis | Passed. [Evidence](docs/validation/PHASE-5.md#p5-13--regime-performance) |
| P5-14 | Implement profit concentration analysis | Passed. [Evidence](docs/validation/PHASE-5.md#p5-14--profit-concentration) |
| P5-15 | Implement signal and rejection diagnostics | Passed. [Evidence](docs/validation/PHASE-5.md#p5-15--signal-and-rejection-diagnostics) |
| P5-16 | Implement benchmark comparison | Passed. [Evidence](docs/validation/PHASE-5.md#p5-16--benchmark-comparison) |
| P5-17 | Build interactive trade inspector | Passed. [Evidence](docs/validation/PHASE-5.md#p5-17--interactive-trade-inspector) |
| P5-18 | Build analytical chart components | Passed. [Evidence](docs/validation/PHASE-5.md#p5-18--analytical-charts) |
| P5-19 | Build virtualised trade tables | Passed. [Evidence](docs/validation/PHASE-5.md#p5-19--virtualised-trade-tables) |
| P5-20 | Implement multi-experiment comparison | Passed. [Evidence](docs/validation/PHASE-5.md#p5-20--multi-experiment-comparison) |
| P5-21 | Implement deterministic research observations | Passed. [Evidence](docs/validation/PHASE-5.md#p5-21--deterministic-research-observations) |
| P5-22 | Implement metric definitions and contextual help | Passed. [Evidence](docs/validation/PHASE-5.md#p5-22--metric-definitions-and-contextual-help) |
| P5-23 | Link trades and drawdowns to historical charts | Passed. [Evidence](docs/validation/PHASE-5.md#p5-23--historical-chart-links) |
| P5-24 | Implement basic research report exports | Passed. [Evidence](docs/validation/PHASE-5.md#p5-24--research-report-exports) |

## Phase 4 — Strategy Studio

| ID | Task | State |
|---|---|---|
| P4-01 | Establish canonical structured strategy representation | Passed. [Evidence](docs/validation/PHASE-4.md#p4-01--canonical-structured-strategies) |
| P4-02 | Implement component registration and discovery | Passed. [Evidence](docs/validation/PHASE-4.md#p4-02--component-registration-and-discovery) |
| P4-03 | Implement typed component inputs and outputs | Passed. [Evidence](docs/validation/PHASE-4.md#p4-03--typed-component-ports) |
| P4-04 | Implement parameter schema validation | Passed. [Evidence](docs/validation/PHASE-4.md#p4-04--component-parameter-validation) |
| P4-05 | Implement logical condition groups | Passed. [Evidence](docs/validation/PHASE-4.md#p4-05--logical-condition-groups) |
| P4-06 | Implement reusable composite components | Passed. [Evidence](docs/validation/PHASE-4.md#p4-06--reusable-composite-components) |
| P4-07 | Expand indicator library | Passed. [Evidence](docs/validation/PHASE-4.md#p4-07--additional-rolling-indicators) |
| P4-08 | Expand signal and filter library | Passed. [Evidence](docs/validation/PHASE-4.md#p4-08--signal-and-filter-components) |
| P4-09 | Expand sizing and risk components | Passed. [Evidence](docs/validation/PHASE-4.md#p4-09--structured-sizing-and-risk) |
| P4-10 | Implement structured rule editor | Passed. [Evidence](docs/validation/PHASE-4.md#p4-10--structured-rule-editor) |
| P4-11 | Implement visual node editor | Passed. [Evidence](docs/validation/PHASE-4.md#p4-11--visual-node-editor) |
| P4-12 | Synchronise rule and graph representations | Passed. [Evidence](docs/validation/PHASE-4.md#p4-12--shared-rule-and-graph-definition) |
| P4-13 | Implement custom Python component interface | Passed. [Evidence](docs/validation/PHASE-4.md#p4-13--python-component-interface) |
| P4-14 | Implement programmatic strategy interface | Passed. [Evidence](docs/validation/PHASE-4.md#p4-14--programmatic-strategy-interface) |
| P4-15 | Implement approved-code execution isolation | Passed. [Evidence](docs/validation/PHASE-4.md#p4-15--approved-code-execution-isolation) |
| P4-16 | Integrate Monaco source editor | Passed. [Evidence](docs/validation/PHASE-4.md#p4-16--monaco-source-editor) |
| P4-17 | Integrate external editor support | Passed. [Evidence](docs/validation/PHASE-4.md#p4-17--external-editor-support) |
| P4-18 | Implement strategy drafts and versioning | Passed. [Evidence](docs/validation/PHASE-4.md#p4-18--strategy-drafts-and-versioning) |
| P4-19 | Implement component versioning | Passed. [Evidence](docs/validation/PHASE-4.md#p4-19--component-versioning) |
| P4-20 | Implement strategy branching and lineage | Passed. [Evidence](docs/validation/PHASE-4.md#p4-20--strategy-branching-and-lineage) |
| P4-21 | Implement optional strategy creation wizard | Passed. [Evidence](docs/validation/PHASE-4.md#p4-21--strategy-creation-wizard) |
| P4-22 | Implement component metadata and contextual explanations | Passed. [Evidence](docs/validation/PHASE-4.md#p4-22--component-metadata-and-contextual-explanations) |
| P4-23 | Implement universal inspector foundation | Passed. [Evidence](docs/validation/PHASE-4.md#p4-23--universal-inspector-foundation) |
| P4-24 | Implement interactive signal previews | Passed. [Evidence](docs/validation/PHASE-4.md#p4-24--interactive-signal-previews) |
| P4-25 | Implement accepted and rejected signal inspection | Passed. [Evidence](docs/validation/PHASE-4.md#p4-25--accepted-and-rejected-signal-inspection) |
| P4-26 | Implement strategy verification tools | Passed. [Evidence](docs/validation/PHASE-4.md#p4-26--strategy-verification-tools) |
| P4-27 | Implement strategy templates and cloning | Passed. [Evidence](docs/validation/PHASE-4.md#p4-27--strategy-templates-and-cloning) |

## Phase 3 — Research Engine

| ID | Task | State |
|---|---|---|
| P3-01 | Define simulation clock and event contracts | Passed. [Evidence](docs/validation/PHASE-3.md#p3-01--simulation-clock-and-events) |
| P3-02 | Define strategy runtime interface | Passed. [Evidence](docs/validation/PHASE-3.md#p3-02--strategy-runtime-interface) |
| P3-03 | Implement chronological market data access | Passed. [Evidence](docs/validation/PHASE-3.md#p3-03--chronological-market-access) |
| P3-04 | Implement indicator warm-up behaviour | Passed. [Evidence](docs/validation/PHASE-3.md#p3-04--indicator-warm-up) |
| P3-05 | Implement strategy evaluation | Passed. [Evidence](docs/validation/PHASE-3.md#p3-05--strategy-evaluation) |
| P3-06 | Implement simulated order lifecycle | Passed. [Evidence](docs/validation/PHASE-3.md#p3-06--simulated-order-lifecycle) |
| P3-07 | Implement market order execution | Passed. [Evidence](docs/validation/PHASE-3.md#p3-07--market-order-execution) |
| P3-08 | Implement explicit execution timing | Passed. [Evidence](docs/validation/PHASE-3.md#p3-08--execution-timing) |
| P3-09 | Implement fees and slippage | Passed. [Evidence](docs/validation/PHASE-3.md#p3-09--fees-and-slippage) |
| P3-10 | Implement quantity and price rounding | Passed. [Evidence](docs/validation/PHASE-3.md#p3-10--price-and-quantity-rounding) |
| P3-11 | Implement cash and asset accounting | Passed. [Evidence](docs/validation/PHASE-3.md#p3-11--cash-and-asset-accounting) |
| P3-12 | Implement position management | Passed. [Evidence](docs/validation/PHASE-3.md#p3-12--position-management) |
| P3-13 | Implement basic risk management | Passed. [Evidence](docs/validation/PHASE-3.md#p3-13--basic-risk-management) |
| P3-14 | Implement equity tracking | Passed. [Evidence](docs/validation/PHASE-3.md#p3-14--equity-tracking) |
| P3-15 | Implement stop-loss and take-profit policies | Passed. [Evidence](docs/validation/PHASE-3.md#p3-15--protective-exit-policies) |
| P3-16 | Implement decision tracing | Passed. [Evidence](docs/validation/PHASE-3.md#p3-16--decision-tracing) |
| P3-17 | Implement trade history | Passed. [Evidence](docs/validation/PHASE-3.md#p3-17--trade-history) |
| P3-18 | Implement core performance metrics | Passed. [Evidence](docs/validation/PHASE-3.md#p3-18--performance-metrics) |
| P3-19 | Implement experiment configurations | Passed. [Evidence](docs/validation/PHASE-3.md#p3-19--experiment-configurations) |
| P3-20 | Implement backtesting worker | Passed. [Evidence](docs/validation/PHASE-3.md#p3-20--backtesting-worker) |
| P3-21 | Implement result artifact persistence | Passed. [Evidence](docs/validation/PHASE-3.md#p3-21--result-artifact-persistence) |
| P3-22 | Build basic strategy configuration interface | Passed. [Evidence](docs/validation/PHASE-3.md#p3-22--strategy-configuration-interface) |
| P3-23 | Build backtest configuration interface | Passed. [Evidence](docs/validation/PHASE-3.md#p3-23--backtest-configuration-interface) |
| P3-24 | Build initial results dashboard | Passed. [Evidence](docs/validation/PHASE-3.md#p3-24--initial-results-dashboard) |
| P3-25 | Implement buy-and-hold benchmark | Passed. [Evidence](docs/validation/PHASE-3.md#p3-25--buy-and-hold-benchmark) |
| P3-26 | Implement experiment reproducibility | Passed. [Evidence](docs/validation/PHASE-3.md#p3-26--experiment-reproducibility) |
| P3-27 | Implement independent financial reference tests | Passed. [Evidence](docs/validation/PHASE-3.md#p3-27--independent-financial-reference-tests) |

## Phase 2 — Market Explorer

Closed on 7 December 2026. [Entry evidence and v0.2 exit criteria](docs/validation/PHASE-2.md)

| ID | Task | Depends on | State |
|---|---|---|---|
| P2-01 | Define instrument and market data schemas | v0.1 Foundation gate met | Passed. The structural schema and three production validators matched 48 shared fixtures. [Evidence](docs/validation/PHASE-2.md#p2-01--instrument-and-market-data-contract) |
| P2-02 | Implement data-provider interface | P2-01 | Passed. Verified bounded reads and v1 record validation with a fixture provider. [Evidence](docs/validation/PHASE-2.md#p2-02--historical-data-provider-interface) |
| P2-03 | Implement initial cryptocurrency provider | P2-02 | Passed. [Evidence](docs/validation/PHASE-2.md#p2-03--binance-public-spot-adapter) |
| P2-04 | Implement paginated historical downloads | P2-06, P2-11 | Passed. [Evidence](docs/validation/PHASE-2.md#p2-04--paginated-historical-downloads) |
| P2-05 | Implement incremental dataset updates | P2-04 | Passed. [Evidence](docs/validation/PHASE-2.md#p2-05--incremental-dataset-updates) |
| P2-06 | Implement rate-limit and retry handling | P2-03 | Passed. [Evidence](docs/validation/PHASE-2.md#p2-06--binance-rate-limits-and-retries) |
| P2-07 | Implement market data validation | P2-01 | Passed. [Evidence](docs/validation/PHASE-2.md#p2-07--sequence-quality-validation) |
| P2-08 | Implement timestamp and candle normalisation | P2-07 | Passed. [Evidence](docs/validation/PHASE-2.md#p2-08--timestamp-and-candle-normalisation) |
| P2-09 | Implement timeframe resampling | P2-08 | Passed. [Evidence](docs/validation/PHASE-2.md#p2-09--timeframe-resampling) |
| P2-10 | Implement Parquet storage | P2-08 | Passed. [Evidence](docs/validation/PHASE-2.md#p2-10--parquet-candle-storage) |
| P2-11 | Implement dataset fingerprints and versioning | P2-10 | Passed. [Evidence](docs/validation/PHASE-2.md#p2-11--dataset-fingerprints-and-versioning) |
| P2-12 | Implement CSV and Parquet importing | P2-11 | Passed. [Evidence](docs/validation/PHASE-2.md#p2-12--local-market-imports) |
| P2-13 | Build dataset library | P2-04, P2-12 | Passed. [Evidence](docs/validation/PHASE-2.md#p2-13--desktop-dataset-library) |
| P2-14 | Build download manager | P2-05, P2-13 | Passed. [Evidence](docs/validation/PHASE-2.md#p2-14--desktop-download-manager) |
| P2-15 | Integrate financial chart rendering | P2-13 | Passed. [Evidence](docs/validation/PHASE-2.md#p2-15--historical-price-chart) |
| P2-16 | Implement chart navigation and crosshairs | P2-15 | Passed. [Evidence](docs/validation/PHASE-2.md#p2-16--chart-navigation-and-crosshairs) |
| P2-17 | Implement volume and indicator overlays | P2-16, P2-18 | Passed. [Evidence](docs/validation/PHASE-2.md#p2-17--volume-and-indicator-overlays) |
| P2-18 | Implement basic indicator calculations | P2-08 | Passed. [Evidence](docs/validation/PHASE-2.md#p2-18--basic-indicator-calculations) |
| P2-19 | Implement basic indicator playground | P2-17 | Passed. [Evidence](docs/validation/PHASE-2.md#p2-19--indicator-playground) |
| P2-20 | Build dataset quality inspector | P2-13 | Passed. [Evidence](docs/validation/PHASE-2.md#p2-20--dataset-quality-inspector) |
| P2-21 | Implement chart templates and saved configurations | P2-17 | Passed. [Evidence](docs/validation/PHASE-2.md#p2-21--saved-chart-settings) |

## Phase 1 — Application foundation

Closed on 7 December 2026 with all 20 tasks verified. [v0.1 Foundation exit gate](docs/validation/PHASE-1.md#phase-1-exit-gate)

| ID | Task | Depends on | State |
|---|---|---|---|
| P1-01 | Initialise the production monorepo | Phase 0 exit gate met | Passed. Verified production workspace discovery, Rust and Python entry points and Quanta Lab from a clean export. [Evidence](docs/validation/PHASE-1.md#p1-01--production-monorepo). |
| P1-02 | Configure dependency management and lockfiles | P1-01 | Passed. Verified all three production locks and the independent Quanta Lab setup. [Evidence](docs/validation/PHASE-1.md#p1-02--production-dependencies-and-lockfiles). |
| P1-03 | Establish TypeScript, Rust and Python contracts | P1-02 | Passed. All three implementations and the schema agreed on 27 message fixtures. [Evidence](docs/validation/PHASE-1.md#p1-03--shared-contracts). |
| P1-04 | Implement Nord Research design tokens | P1-02 | Passed. Browser checks verified contrast, focus, typography, density and motion preferences. [Evidence](docs/validation/PHASE-1.md#p1-04--nord-research-tokens). |
| P1-05 | Develop shared UI components | P1-04 | Passed. Verified native keyboard navigation, visible focus, disabled and busy controls, field errors and checkbox state in WebKitGTK. [Evidence](docs/validation/PHASE-1.md#p1-05--shared-ui-components). |
| P1-06 | Build desktop application shell | P1-02, P1-05 | Passed. The production binary opened, resized and closed on headless Sway with its embedded UI. [Evidence](docs/validation/PHASE-1.md#p1-06--desktop-shell). |
| P1-07 | Implement workspace and document navigation | P1-06 | Passed. Verified workspace switching, tab keyboard navigation, stable document and panel IDs, and local restore. [Evidence](docs/validation/PHASE-1.md#p1-07--workspace-and-document-navigation). |
| P1-08 | Integrate dockable panels | P1-07 | Passed. Verified joins, tab order, splits, resize, maximisation, reset, fallback and native restart restore. [Evidence](docs/validation/PHASE-1.md#p1-08--dockable-panels). |
| P1-09 | Implement settings and theme management | P1-04, P1-06 | Passed. Verified the Nord Research default, live theme and density changes, reset and native restart restore. [Evidence](docs/validation/PHASE-1.md#p1-09--settings-and-theme-management). |
| P1-10 | Implement command palette and keyboard shortcuts | P1-07 | Passed. Verified command discovery, keyboard selection, workspace navigation and Escape dismissal. [Evidence](docs/validation/PHASE-1.md#p1-10--command-palette-and-shortcuts). |
| P1-11 | Establish Python process management | P1-02, P1-06 | Passed. Verified production coordinator startup, visible failure, manual restart and child reaping. [Evidence](docs/validation/PHASE-1.md#p1-11--python-process-management). |
| P1-12 | Implement typed local communication | P1-03, P1-11 | Passed. Verified the production framed Python bridge, negotiation, correlated replies and bounded malformed-input handling. [Evidence](docs/validation/PHASE-1.md#p1-12--typed-local-communication). |
| P1-13 | Establish SQLite persistence and migrations | P1-02 | Passed. Verified a fresh private catalog, v1 migration, failed-migration rollback and restore into a separate profile. [Evidence](docs/validation/PHASE-1.md#p1-13--sqlite-catalog-and-migrations). |
| P1-14 | Implement application logging and diagnostics | P1-06 | Passed. Verified bounded private diagnostics and actionable native failure messages without recording credentials or private paths. [Evidence](docs/validation/PHASE-1.md#p1-14--application-logging-and-diagnostics). |
| P1-15 | Implement global error handling | P1-06, P1-14 | Passed. Verified recoverable UI failures show safe actions and preserve the current workspace, settings and saved state. [Evidence](docs/validation/PHASE-1.md#p1-15--global-error-recovery). |
| P1-16 | Implement basic job scheduling | P1-12, P1-13 | Passed. Verified bounded FIFO slots, cancellation, persistent results and interruption recovery. [Evidence](docs/validation/PHASE-1.md#p1-16--basic-job-scheduling). |
| P1-17 | Implement OpenCode Go provider adapter | P1-06 | Passed. Verified backend-only keys, explicit discovery, bounded text streaming and cancellation. [Evidence](docs/validation/PHASE-1.md#p1-17--opencode-go-provider-adapter). [Live verification](docs/validation/PHASE-1.md#authenticated-trading-mentor-check). |
| P1-18 | Build basic AI Trading Mentor | P1-07, P1-17 | Passed. Verified native opt-in GLM-5.3 requests, streamed replies and explicit synthetic context selection. [Evidence](docs/validation/PHASE-1.md#p1-18--trading-mentor). [Live verification](docs/validation/PHASE-1.md#authenticated-trading-mentor-check). |
| P1-19 | Implement conversation persistence | P1-13, P1-18 | Passed. Verified private GLM-5.3 history, partial-response recovery and continuity after a full native restart. [Evidence](docs/validation/PHASE-1.md#p1-19--conversation-persistence). |
| P1-20 | Establish integration and regression test infrastructure | P1-02 | Passed. Passed the repeatable clean-export and native Sway regression gate for v0.1 Foundation. [Evidence](docs/validation/PHASE-1.md#p1-20--integration-and-regression-checks). |

## Phase 0 — Architecture validation

Closed on 7 December 2026. [Exit evidence](docs/validation/RESULTS.md#phase-0-closeout)

| ID | Phase 0 task | Depends on | State |
|---|---|---|---|
| P0-01 | Inspect Arch Linux toolchain and verify a minimal launch | Workspace and local Git setup | Passed. [Launch evidence](docs/validation/RESULTS.md#p0-01--development-environment). |
| P0-02 | Validate Tauri shell and Wayland/Sway interactions | P0-01 | Passed. [Interaction evidence](docs/validation/RESULTS.md#p0-02--tauri-and-wayland). |
| P0-03 | Validate docking, layout restoration and detached windows | P0-02 | Passed. [Docking and detached-window evidence](docs/validation/RESULTS.md#p0-03--dockable-workspace). |
| P0-04 | Validate financial and analytical charts | P0-02 | Passed for bounded rendering with 10k, 100k, 500k and 1M synthetic inputs on Sway. [Chart evidence](docs/validation/RESULTS.md#p0-04--financial-and-analytical-charts). |
| P0-05 | Validate graph, code and canvas editors | P0-02 | Passed on Sway for the prototype editors and linked cards. [Editor evidence](docs/validation/RESULTS.md#p0-05--visual-editors-and-canvas). |
| P0-06 | Validate Python lifecycle | P0-01 | Passed for the development and relocated runtime probe. [Lifecycle evidence](docs/validation/RESULTS.md#p0-06--python-runtime-lifecycle). |
| P0-07 | Validate typed local IPC and artifact transfer | P0-02, P0-06 | Passed on both transports. Framed subprocess streams selected. [IPC evidence](docs/validation/RESULTS.md#p0-07--local-communication). |
| P0-08 | Validate workers, scheduling, cancellation and recovery | P0-06, P0-07 | Passed for bounded synthetic jobs and persisted recovery. [Worker evidence](docs/validation/RESULTS.md#p0-08--workers-and-scheduling). |
| P0-09 | Validate SQLite, Parquet, DuckDB and reproducibility | P0-06 | Passed for the headless synthetic probe, up to 1M candles. [Storage evidence](docs/validation/RESULTS.md#p0-09--storage-and-reproducibility). |
| P0-10 | Acquire, verify and render public historical data | P0-04, P0-09 | Passed for two days of Binance BTC/USDT spot candles and native offline reopen. [Market data evidence](docs/validation/RESULTS.md#p0-10--historical-data-acquisition). |
| P0-11 | Validate reference simulation and accounting | P0-06, P0-09 | Passed for the headless BTC/USDT simulator, independent fixtures and offline catalog replay. [Reference evidence](docs/validation/RESULTS.md#p0-11--reference-engine). |
| P0-12 | Validate strategy contracts and fast-engine feasibility | P0-11 | Passed for the versioned strategy contract and bounded spot batch mode. [Parity and timings](docs/validation/RESULTS.md#p0-12--strategy-contract-and-fast-engine-feasibility). |
| P0-13 | Validate OpenCode Go runtime integration | P0-02, P0-07, user-configured provider access for live cases | Passed for native authenticated chat and streaming on Iceman Contributor Free, with public discovery and local mock cases verified. [Runtime evidence](docs/validation/RESULTS.md#p0-13--opencode-go-runtime-integration). |
| P0-14 | Validate Codex-to-OpenCode delegation | P0-01, user reauthorisation and configured OpenCode for new agent runs | Paused. Deferred from the Phase 0 exit gate by D-31. [Partial evidence and remaining cases](docs/validation/RESULTS.md#p0-14--development-delegation). |

## First working session record

- [x] Inspect the workspace and initialise local Git when the root is confirmed. Record the repository path and remote check without printing unrelated machine configuration.
- [x] Capture the installed versions and missing prerequisites in the [environment report](docs/validation/ENVIRONMENT.md).
- [x] Define the P0-01 build and launch check. Start Quanta Lab and record actual evidence or the exact blocker.
- [x] Capture the original P0-14 implementation and read-only review smoke runs. The remaining delegation cases are paused.
- [x] Update this tracker, [status](STATUS.md) and [results](docs/validation/RESULTS.md).

Use `Planned`, `Ready`, `In progress`, `Paused`, `Blocked`, `Passed` or `Failed`. Link evidence beside any terminal state and record the condition for resuming a paused or blocked task.

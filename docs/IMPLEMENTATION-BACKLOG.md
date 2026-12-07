# Quanta implementation backlog

The root [task tracker](../TASKS.md) records active work, dependencies and acceptance evidence. Use the matching [roadmap gate](ROADMAP.md) to define implementation checkpoints and [test evidence](TESTING.md). Break down tasks against the actual repository before implementation.

## Phase 1 — Application foundation

| ID | Planned work |
|---|---|
| P1-01 | Initialise production monorepo ([scope and checks](#p1-01-kickoff)) |
| P1-02 | Configure dependency management and lockfiles ([setup and checks](../README.md#production-dependency-setup)) |
| P1-03 | Establish TypeScript, Rust and Python contracts ([production v1 message contract](LOCAL-IPC.md#production-v1-message-contract)) |
| P1-04 | Implement Nord Research design tokens ([token usage](UI-UX.md#nord-research-tokens)) |
| P1-05 | Develop shared UI components ([controls and interaction](UI-UX.md#shared-controls)) |
| P1-06 | Build desktop application shell ([build and launch](../README.md#build-and-launch-quanta)) |
| P1-07 | Implement workspace and document navigation ([navigation and IDs](UI-UX.md#workspace-and-document-navigation)) |
| P1-08 | Integrate dockable panels ([docking and layout restore](UI-UX.md#dockable-panels)) |
| P1-09 | Implement settings and theme management ([appearance preferences](UI-UX.md#appearance-settings)) |
| P1-10 | Implement command palette and keyboard shortcuts |
| P1-11 | Establish Python process management |
| P1-12 | Implement typed local communication |
| P1-13 | Establish SQLite persistence and migrations |
| P1-14 | Implement application logging and diagnostics |
| P1-15 | Implement global error handling |
| P1-16 | Implement basic job scheduling |
| P1-17 | Implement OpenCode Go provider adapter |
| P1-18 | Build basic AI Trading Mentor |
| P1-19 | Implement conversation persistence |
| P1-20 | Establish integration and regression test infrastructure ([foundation gate](TESTING.md#foundation-regression-gate)) |

### P1-01 kickoff

At the Phase 0 baseline `0986925`, all React, Rust and Python manifests and lockfiles belonged to Quanta Lab. The [architecture layout](ARCHITECTURE.md#working-layout) gives each production boundary a home.

| Production path | Ownership |
|---|---|
| `apps/desktop/` | React view and Tauri host. The host owns desktop permissions, runtime lifecycle and provider credentials. |
| `packages/contracts/` | Shared versioned schemas and examples for typed boundaries. |
| `research/` | Python coordinator, workers and research domain. |

- [x] Review the current paths, manifests and Phase 0 evidence. Retain `prototypes/quanta-lab/` and `tests/reference/` as independently runnable baselines.
- [x] Initialise the production layout and [document its entry points](../README.md#production-monorepo). The scaffold establishes the package and crate boundaries with no prototype code promotion.
- [x] Verify from a clean export that the production structure resolves as documented and the Quanta Lab and reference checks still run from their original locations. [P1-01 evidence](validation/PHASE-1.md#p1-01--production-monorepo)

P1-02 established the production dependency policy and lockfiles. P1-03 established the shared message payloads. P1-06 added the native desktop shell. P1-07 owns workspace and document navigation and P1-12 owns IPC transport and session behavior. The [task tracker](../TASKS.md#phase-1--application-foundation) records dependencies and current states for all 20 Phase 1 tasks.

## Phase 2 — Market Explorer

| ID | Planned work |
|---|---|
| P2-01 | Define instrument and market data schemas ([contract](RESEARCH-ENGINE.md#production-v1-market-data-contract) · [evidence](validation/PHASE-2.md#p2-01--instrument-and-market-data-contract)) |
| P2-02 | Implement data-provider interface |
| P2-03 | Implement initial cryptocurrency provider |
| P2-04 | Implement paginated historical downloads |
| P2-05 | Implement incremental dataset updates |
| P2-06 | Implement rate-limit and retry handling |
| P2-07 | Implement market data validation |
| P2-08 | Implement timestamp and candle normalisation |
| P2-09 | Implement timeframe resampling |
| P2-10 | Implement Parquet storage |
| P2-11 | Implement dataset fingerprints and versioning |
| P2-12 | Implement CSV and Parquet importing |
| P2-13 | Build dataset library |
| P2-14 | Build download manager |
| P2-15 | Integrate financial chart rendering |
| P2-16 | Implement chart navigation and crosshairs |
| P2-17 | Implement volume and indicator overlays |
| P2-18 | Implement basic indicator calculations |
| P2-19 | Implement basic indicator playground |
| P2-20 | Build dataset quality inspector |
| P2-21 | Implement chart templates and saved configurations |

### P2-01 kickoff

Establish a provider-neutral contract for historical spot instruments and OHLCV. Define stable instrument identity and base/quote precision, UTC open and close times, availability, completeness, exact values, and source snapshot provenance. Use the production schema and shared fixture pattern from P1-03. [Implementation plan](superpowers/plans/2026-12-07-market-data-contract.md)

P2-01 passes when the schema and the three production validators agree on structure and the runtime validators agree on semantic rejections and canonical round trips. Fixtures cover precision, chronology, incomplete bars, invalid OHLCV, and missing or mismatched provenance. Provider selection, download and import, sequence quality checks, resampling and snapshot fingerprinting have their own tasks. [Phase 2 validation](validation/PHASE-2.md#p2-01--instrument-and-market-data-contract)

Build the provider and normalisation paths on the contract, then make the first public download publish a verified immutable snapshot. Build the library, charting and quality inspection on those snapshots. The [task tracker](../TASKS.md#phase-2--market-explorer) records the dependencies, including the storage and retry prerequisites for P2-04. [Market data baseline](validation/RESULTS.md#p0-10--historical-data-acquisition)

## Phase 3 — Research Engine

| ID | Planned work |
|---|---|
| P3-01 | Define simulation clock and event contracts |
| P3-02 | Define strategy runtime interface |
| P3-03 | Implement chronological market data access |
| P3-04 | Implement indicator warm-up behaviour |
| P3-05 | Implement strategy evaluation |
| P3-06 | Implement simulated order lifecycle |
| P3-07 | Implement market order execution |
| P3-08 | Implement explicit execution timing |
| P3-09 | Implement fees and slippage |
| P3-10 | Implement quantity and price rounding |
| P3-11 | Implement cash and asset accounting |
| P3-12 | Implement position management |
| P3-13 | Implement basic risk management |
| P3-14 | Implement equity tracking |
| P3-15 | Implement stop-loss and take-profit policies |
| P3-16 | Implement decision tracing |
| P3-17 | Implement trade history |
| P3-18 | Implement core performance metrics |
| P3-19 | Implement experiment configurations |
| P3-20 | Implement backtesting worker |
| P3-21 | Implement result artifact persistence |
| P3-22 | Build basic strategy configuration interface |
| P3-23 | Build backtest configuration interface |
| P3-24 | Build initial results dashboard |
| P3-25 | Implement buy-and-hold benchmark |
| P3-26 | Implement experiment reproducibility |
| P3-27 | Implement independent financial reference tests |

## Phase 4 — Strategy Studio

| ID | Planned work |
|---|---|
| P4-01 | Establish canonical structured strategy representation |
| P4-02 | Implement component registration and discovery |
| P4-03 | Implement typed component inputs and outputs |
| P4-04 | Implement parameter schema validation |
| P4-05 | Implement logical condition groups |
| P4-06 | Implement reusable composite components |
| P4-07 | Expand indicator library |
| P4-08 | Expand signal and filter library |
| P4-09 | Expand sizing and risk components |
| P4-10 | Implement structured rule editor |
| P4-11 | Implement visual node editor |
| P4-12 | Synchronise rule and graph representations |
| P4-13 | Implement custom Python component interface |
| P4-14 | Implement programmatic strategy interface |
| P4-15 | Implement approved-code execution isolation |
| P4-16 | Integrate Monaco source editor |
| P4-17 | Integrate external editor support |
| P4-18 | Implement strategy drafts and versioning |
| P4-19 | Implement component versioning |
| P4-20 | Implement strategy branching and lineage |
| P4-21 | Implement optional strategy creation wizard |
| P4-22 | Implement component metadata and contextual explanations |
| P4-23 | Implement universal inspector foundation |
| P4-24 | Implement interactive signal previews |
| P4-25 | Implement accepted and rejected signal inspection |
| P4-26 | Implement strategy verification tools |
| P4-27 | Implement strategy templates and cloning |

## Phase 5 — Analytics Studio

| ID | Planned work |
|---|---|
| P5-01 | Establish metric calculation registry |
| P5-02 | Implement return and profitability analysis |
| P5-03 | Implement risk-adjusted performance metrics |
| P5-04 | Implement drawdown analysis |
| P5-05 | Implement return distributions |
| P5-06 | Implement trade expectancy and statistics |
| P5-07 | Implement holding-period analysis |
| P5-08 | Implement maximum favourable and adverse excursion |
| P5-09 | Implement losing and winning streak analysis |
| P5-10 | Implement cost attribution |
| P5-11 | Implement exposure analysis |
| P5-12 | Implement market regime classification |
| P5-13 | Implement regime performance analysis |
| P5-14 | Implement profit concentration analysis |
| P5-15 | Implement signal and rejection diagnostics |
| P5-16 | Implement benchmark comparison |
| P5-17 | Build interactive trade inspector |
| P5-18 | Build analytical chart components |
| P5-19 | Build virtualised trade tables |
| P5-20 | Implement multi-experiment comparison |
| P5-21 | Implement deterministic research observations |
| P5-22 | Implement metric definitions and contextual help |
| P5-23 | Link trades and drawdowns to historical charts |
| P5-24 | Implement basic research report exports |

## Phase 6 — Experiment Lab

| ID | Planned work |
|---|---|
| P6-01 | Implement production fast research engine |
| P6-02 | Implement engine compatibility detection |
| P6-03 | Establish cross-engine equivalence tests |
| P6-04 | Implement experiment queue |
| P6-05 | Implement parallel research workers |
| P6-06 | Implement resource budgets and concurrency limits |
| P6-07 | Implement progress and intermediate results |
| P6-08 | Implement cancellation and checkpointing |
| P6-09 | Implement batch backtesting |
| P6-10 | Implement parameter constraints and search spaces |
| P6-11 | Implement exhaustive grid search |
| P6-12 | Implement random search |
| P6-13 | Integrate Optuna-based intelligent search |
| P6-14 | Implement multi-objective optimisation |
| P6-15 | Implement Pareto analysis |
| P6-16 | Implement robustness-first objectives |
| P6-17 | Implement chronological dataset partitions |
| P6-18 | Implement walk-forward validation |
| P6-19 | Implement appropriate Monte Carlo and resampling methods |
| P6-20 | Implement statistical uncertainty analysis |
| P6-21 | Implement parameter sensitivity analysis |
| P6-22 | Implement component ablation studies |
| P6-23 | Implement execution-cost sensitivity |
| P6-24 | Implement experiment lineage |
| P6-25 | Implement reusable experiment templates |
| P6-26 | Build research command centre |
| P6-27 | Build optimisation visualisations |
| P6-28 | Implement interrupted-job recovery |

## Phase 7 — Interactive laboratories

| ID | Planned work |
|---|---|
| P7-01 | Implement interactive historical replay runtime |
| P7-02 | Implement playback controls and simulation clock |
| P7-03 | Implement future-data visibility restrictions |
| P7-04 | Implement manual simulated trading |
| P7-05 | Implement strategy execution during replay |
| P7-06 | Implement event and signal stepping |
| P7-07 | Implement breakpoints and conditional pauses |
| P7-08 | Implement replay position and order inspectors |
| P7-09 | Implement saved replay sessions |
| P7-10 | Implement replay branching |
| P7-11 | Implement manual versus automated comparisons |
| P7-12 | Implement configurable synthetic market generation |
| P7-13 | Implement scenario templates |
| P7-14 | Implement compound market scenarios |
| P7-15 | Implement deterministic scenario seeds |
| P7-16 | Expand indicator playground |
| P7-17 | Implement simultaneous indicator comparisons |
| P7-18 | Implement component behavioural visualisations |
| P7-19 | Implement advanced strategy debugging |
| P7-20 | Implement temporary scratchpad workspaces |
| P7-21 | Implement scratchpad recovery |
| P7-22 | Implement promotion into permanent research objects |
| P7-23 | Link replay, strategy inspection and analytics |
| P7-24 | Implement market bookmarks and annotations |

## Phase 8 — Portfolio Lab and advanced execution

| ID | Planned work |
|---|---|
| P8-01 | Expand instrument specifications |
| P8-02 | Implement multi-asset simulation |
| P8-03 | Implement multi-timeframe strategy support |
| P8-04 | Implement multi-strategy scheduling |
| P8-05 | Implement shared and isolated capital allocation |
| P8-06 | Implement simultaneous positions |
| P8-07 | Implement conflicting-order resolution |
| P8-08 | Implement advanced limit and conditional orders |
| P8-09 | Implement partial fills and liquidity assumptions |
| P8-10 | Implement short-position accounting |
| P8-11 | Implement perpetual futures instrument models |
| P8-12 | Implement margin and leverage accounting |
| P8-13 | Implement funding payments |
| P8-14 | Implement mark-price accounting |
| P8-15 | Implement liquidation simulation |
| P8-16 | Implement portfolio risk constraints |
| P8-17 | Implement portfolio rebalancing |
| P8-18 | Implement allocation optimisation |
| P8-19 | Implement strategy contribution analysis |
| P8-20 | Implement correlation analysis |
| P8-21 | Implement concentration and exposure analysis |
| P8-22 | Implement portfolio stress testing |
| P8-23 | Build portfolio construction interface |
| P8-24 | Build portfolio analytics workspace |
| P8-25 | Establish independent portfolio and derivatives reference tests |

## Phase 9 — AI and connected research

| ID | Planned work |
|---|---|
| P9-01 | Expand AI provider capabilities |
| P9-02 | Implement independent AI role configurations |
| P9-03 | Implement dynamic model discovery |
| P9-04 | Implement supported reasoning controls |
| P9-05 | Implement AI context manager |
| P9-06 | Add explicit research-object selection and outbound context preview |
| P9-07 | Add scoped research metadata tools and stable source links |
| P9-08 | Build research-aware collaborator and reviewable draft proposals |
| P9-09 | Connect local conversations, run summaries, notes and hypotheses |
| P9-10 | Add local search, tags, bookmarks and research history |
| P9-11 | Verify role isolation, action scope, degraded behavior and evidence links |

The Phase 9 additions from P9-06 onward and the Phase 10–11 breakdown below are proposed reconstructions.

## Phase 10 — Research canvas and interoperability

| ID | Planned work |
|---|---|
| P10-01 | Persist canvases with linked charts, notes, tables and experiment cards |
| P10-02 | Support layouts, grouping, object linking and canvas restoration |
| P10-03 | Expand workspace themes, keyboard controls and detached-pane behaviour |
| P10-04 | Export data, strategy revisions and experiments with versioned manifests |
| P10-05 | Validate portable imports and conflicts with source and trust controls |
| P10-06 | Offer local backups and verify restored catalog and artifact integrity |
| P10-07 | Provide CLI utilities for supported maintenance, verification and portable workflows |

## Phase 11 — Integration and release

| ID | Planned work |
|---|---|
| P11-01 | Verify release packaging and clean installation on target Linux |
| P11-02 | Run full market, research, replay, portfolio, AI and export journeys |
| P11-03 | Verify worker stability, offline UX and local recovery after interruption |
| P11-04 | Check reproducibility, migration, security and performance regressions |
| P11-05 | Document known limitations, supported workflows and recovery procedures |
| P11-06 | Record release evidence and checkpoint the local release |

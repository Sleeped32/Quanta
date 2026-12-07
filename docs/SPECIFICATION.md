# Quanta product specification

**Documentation baseline 1.0 · 7 December 2026.** Product requirements in this document apply at their roadmap milestone. Technology candidates and handoff defaults are tracked in [decisions](DECISIONS.md).

## Product and scope

Quanta is a personal graphical Linux workstation for exploring markets, building algorithmic strategies and understanding their behaviour through reproducible research. The primary target is Arch Linux with Sway. The first asset class is cryptocurrency, starting with historical spot OHLCV and progressing to multiple assets, short positions and derivatives in simulation. Supporting CLI utilities can run useful checks or exports independently of the desktop.

A user can go directly from an interesting candle to an indicator experiment, a strategy, a simulation or an annotation. Persistent projects and strategy families are optional organising tools. Learning is self-directed through explanations, interactive demonstrations, formulas and a conversational mentor. Tutorials, skill levels, prescribed research steps and unsolicited lessons are outside scope. The optional strategy wizard simply assembles components.

Workspaces, datasets, experiment state and research notes are primarily local. Previously stored research can be used offline. Historical download and optional AI requests need connectivity. Optional local backup and portable exports support ownership. Live orders, trading credentials, commercial distribution, multi-user collaboration, cloud hosting and Windows, macOS or mobile builds are outside the planned research delivery.

## Functional requirements

| ID | Requirement | Formal acceptance and phase |
|---|---|---|
| Q-01 | Persistent, dockable workspace with navigation, settings, keyboard commands and Nord Research default | P1 restores a saved workspace with stable panel and object identities |
| Q-02 | Historical cryptocurrency acquisition through extensible public adapters, incremental updates, import, validation and immutable snapshots | P2 reopens a validated public dataset offline with matching identity and quality report |
| Q-03 | Shared financial charting and indicator exploration with linked visuals | P2 verifies plots and calculations, P5–P7 add research links, drawing, replay and comparisons |
| Q-04 | Reproducible, chronological event-driven simulation with explicit execution assumptions | P3 reconciles independent fixtures and reproduces a saved real-data run |
| Q-05 | Draft and version custom strategies through rules, visual nodes and Python, with optional assembly wizard | P4 round-trips supported definitions between rule and graph editors and tests version pinning and approved Python execution |
| Q-06 | Component library with inspectable semantics and reusable composites | P4 shares component contracts and calculations across editor, inspector, chart and simulation |
| Q-07 | Detailed analytics and deterministic observations with evidence links, benchmarks and comparisons | P5 traces a metric or abnormal event to source trades, decisions and data, and reconciles independent metrics |
| Q-08 | Fast engine for compatible strategies, repeatable batch and optimisation experiments, validation and resource control | P6 reproduces selected trials, preserves result state after interruption, and verifies parity against the reference engine |
| Q-09 | Historical replay, manual sandbox, strategy debugging, synthetic scenarios and disposable scratchpads | P7 replays through the same ledger, hides future data and promotes an experiment to permanent research on request |
| Q-10 | Multi-asset, multi-strategy portfolio simulation with shared and isolated capital and advanced execution | P8 independently verifies competing orders, exposures, contribution, allocation and supported derivative accounting |
| Q-11 | Optional AI mentorship and a research-aware collaborator with discoverable capabilities and explicit context | P1 demonstrates mentor chat, P9 verifies role settings, context controls and trustworthy references and proposed actions |
| Q-12 | Research history, notes, lineage and connected knowledge | P9 follows stable relationships across strategies, runs, charts, conversations, notes and hypotheses |
| Q-13 | Research canvas, advanced workspace customisation, portable import/export and local recovery | Proposed P10 exit demonstrates a reopenable canvas, round-trip export/import and backup restoration |
| Q-14 | Resilient, maintainable application with diagnostics and local-first security | Cross-phase checks and proposed P11 release gate verify clean install, recovery, documented limits and regression coverage |

## Market observations and charting

Provide symbol and timeframe selection, dataset search, download status and cancellation, cache visibility, quality reports and CSV/Parquet importing. Start with UTC OHLCV, completeness, exchange provenance and instrument precision. Extend to historical trades, book events, funding, mark prices and index prices when supported. Keep gaps and duplicates visible. Distinguish source data, normalised bars, resampling, synthetic scenarios and incomplete observations.

Charts share data, indicators and selection models. Support candlesticks, OHLC, line and area views, linear and log scales where valid, navigation, volume, multi-pane indicators, draw/measure tools, bookmarks, linked cursors/ranges and annotations for trades, orders, decisions and rejections. The inspector ties chart values to dataset version, calculation and timestamp.

## Strategy and research

A strategy revision has a stable identity, version, component versions and dependencies, validated parameters, data and warm-up requirements, entry/exit rules, sizing, risk, runtime compatibility and optional hypothesis, notes and tags. Drafts remain editable. Published revisions and experiment inputs retain their lineage. Rule and graph editors share a canonical representation. User-approved Python can extend either representation through components, or define a complete programmatic strategy with discoverable parameters.

Run single backtests, independent batches, controlled comparisons, parameter sweeps, ablations, walk-forward checks, robustness and stress experiments, portfolio simulations and execution sensitivity studies. A job queue exposes progress, priority, results, cancellation, resource caps and diagnostics. Preserve completed optimisation trials where a repeatable checkpoint is feasible.

Optimisation includes bounded grid, random and intelligent search, multi-objective tradeoffs and robustness-first scoring. Provide heatmaps, Pareto frontiers, trial histories and performance distributions. Retain objectives, trial counts, seeds, data reuse and labelled validation windows. A best historical candidate is presented with its assumptions and evidence.

Analytics cover returns, drawdowns and recovery, exposure, costs, realised and unrealised P&L, trade statistics, duration, maximum favourable and adverse excursion, signal and rejection traces, rolling and regime comparisons, sensitivity, statistical uncertainty and benchmarks. Expose formulas, units, periodicity, annualisation and undefined reasons. Deterministic observations link to evidence and work offline.

## Interactive labs and portfolio

Replay offers playback, event and signal steps, breakpoints, branching and side-by-side manual versus strategy activity. Scenarios support deterministic seeded generation and configurable trends, volatility, gaps and compound regimes. Label synthetic data at the chart, run and export. Scratchpads support recovery and optional promotion to a strategy, dataset, note or run. The indicator playground uses the same component library and historical access constraints as the rest of Quanta.

Portfolio runs use a shared event and accounting model for capital competition, concurrent positions, order conflicts, concentration and rebalancing. Show portfolio and individual contributions, cross-strategy correlations, exposure, allocation and stress outcomes. Bind derivatives results to specific model conventions and source data. See the [research engine](RESEARCH-ENGINE.md).

## Connected research and exports

Search local objects by title, tags and identifiers. Pin observations, write notes, connect hypotheses to evidence, branch strategy revisions and open original sources from charts, runs, traces and AI references. The research canvas arranges linked charts, notes, tables and experiment cards without creating competing definitions. Restore canvas and workspace state independently of underlying data.

Offer portable CSV and Parquet for tables and market series, plus versioned structured manifests for strategy, experiment and research exports. Include source/version identifiers, assumptions and references. Include dataset bytes or code only when selected. Destructive imports, trust of code and manual conflict resolution stay explicit.

## Cross-cutting quality

Target responsive keyboard- and pointer-driven interaction on the actual laptop. Show empty, loading, partial, stale, offline, cancelled and failed states with recovery actions. Keep run and artifact state durable after interruption. Make financial results auditable, identify unresolved ambiguity and reject unsupported engine features. Verify every milestone against the [roadmap](ROADMAP.md), [testing](TESTING.md) and [security](SECURITY.md).

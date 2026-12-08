# Quanta roadmap

Phases 0–6 are complete. Phase 7 is active. Version numbers describe usable milestones. The mentor ships early, and the event-driven engine precedes the production fast engine.

| Phase | Usable milestone | Scope and exit gate |
|---|---|---|
| 0 — Architecture validation | Quanta Lab | [Exit gate met](validation/PLAN.md#phase-0-exit-gate). Verified the desktop, editors, Python lifecycle, local IPC, workers, storage, public data, reference engine, fast parity and Go API. The owner deferred the paused P0-14 delegation investigation. |
| 1 — Application foundation | v0.1 Foundation | [Exit gate met](validation/PHASE-1.md#phase-1-exit-gate). Launch and restore a persistent workspace, use settings and keyboard controls, exercise the Python bridge and job stack, and use the basic conversational AI mentor. |
| 2 — Market Explorer | v0.2 Market workstation | [Exit gate met](validation/PHASE-2.md#phase-2-exit-gate). Acquire or import, validate and version real public cryptocurrency data. Reopen offline and explore with interactive financial charts and independently verified indicators. |
| 3 — Research Engine | v0.3 Research workstation | [Exit gate met](validation/PHASE-3.md#phase-3-exit-gate). Select historical data and strategy, configure execution, run in a worker, inspect and save results, reopen the experiment and reproduce it. Pass chronological and independent ledger checks. |
| 4 — Strategy Studio | v0.4 Strategy workstation | [Exit gate met](validation/PHASE-4.md#phase-4-exit-gate). Build and verify a new strategy through rules and graphs, extend it with approved Python, inspect its signals and reproduce runs on saved revisions. Preserve structured logic in editor round-trips. |
| 5 — Analytics Studio | Expands v0.4 research inspection | [Exit gate met](validation/PHASE-5.md#phase-5-exit-gate). Explain backtest outcomes down to market, decision and fill evidence. Verify metrics independently and export traceable results. |
| 6 — Experiment Lab | v0.5 Quantitative laboratory | [Checkpoint complete](validation/PHASE-6.md#phase-6-checkpoint). Repeat optimisation, retain partial trials, compare candidates and demonstrate chronological validation. Verify fast/event-driven parity for supported cases and surface incompatibility. |
| 7 — Interactive laboratories | v0.6 Market sandbox | [In progress](validation/PHASE-7.md). Move between replay, debugging, indicators, scratchpads and synthetic scenarios. Verify chronology and use the reference ledger in both auto and manual simulation. |
| 8 — Portfolio Lab and advanced execution | v0.7 Portfolio workstation | Run several strategies and instruments simultaneously with deterministic capital contention, shared or isolated accounting and verified instrument-specific derivatives conventions. |
| 9 — AI and connected research | v0.8 Connected research | Expand independent AI role settings, research context, history and linked notes. Verify sourced explanations and user-controlled drafts with real and mock cases. |
| 10 — Research canvas and interoperability | v0.9 Complete workstation | Build a saved, navigable canvas and advanced workspace options. Demonstrate portable data and research round-trips, plus verified local recovery. |
| 11 — Integration and release | v1.0 Quanta | Verify integrated end-to-end flows on Arch/Sway, clean installation, offline use, migration and restoration, security, responsiveness and known limits. |

The source roadmap is visible through early Phase 9. The later gates and Phase 9–11 work breakdown are reconstruction anchored in the visible v0.8–v1.0 milestones. Treat the added task detail as proposed until its phase starts. See [decisions](DECISIONS.md) and the [implementation backlog](IMPLEMENTATION-BACKLOG.md).

## Phase prerequisites and checkpoints

- Phase 2 starts at [P2-01, instrument and market-data schemas](IMPLEMENTATION-BACKLOG.md#p2-01-kickoff). Confirm each phase gate using observed results before promotion.
- Begin product delivery with the workspace, mentor and persistence. Add the smallest complete market-data workflow before production simulation.
- Build a trusted reference-engine path and meaningful analytics before performance and strategy discovery. Route unsupported strategies to a user-visible choice.
- Keep replay, optimisation and portfolio outcomes tied to the same versioned research contracts. Keep runtime AI optional throughout.
- Record shipped scope and open limitations at each milestone in the root changelog and status. Publish verified checkpoints using the [repository Git workflow](../AGENTS.md#git).

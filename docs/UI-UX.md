# Quanta UI and UX

Design a keyboard-friendly, information-dense desktop workstation that remains usable in a narrow Sway tile. Use the default **Nord Research** theme with dark polar-night surfaces, cool cyan/blue accents and a neutral high-contrast text scale. Start from a small token set for surface elevation, typography, borders, focus, chart colours and state. Pair status colours with text or symbols. Use tabular numbers for time, prices and financial metrics. Offer readable contrast and user-controlled density.

## Workspace shell

```text
┌─────────────────────────────────────────────────────────────────────────┐
│ Workspace   Market Explorer · BTC/USDT   [Command palette]   Jobs (1)  │
├────────────────┬──────────────────────────────────┬─────────────────────┤
│ Explorer       │ Chart · 1h · historical         │ Inspector           │
│ Datasets       │ Price, volume, overlays         │ Selection / source  │
│ Strategies     ├──────────────────────────────────┤ Definition / inputs │
│ Experiments    │ Trades │ Decisions │ Job output │ Linked evidence     │
└────────────────┴──────────────────────────────────┴─────────────────────┘
```

A workspace is the arrangement and selection state for documents and panels. Use a navigation rail or explorer, central tab groups, a contextual inspector, and a collapsible bottom panel for jobs/results. Save and restore named layouts. Support docking, resizing, tab move, maximisation and a reset action for recovery. Detached panes use the validated native-window plan. Deliberately handle missing objects, monitor changes, stale layout schema and corrupted layout data.

When width is constrained, prioritise the active document. Put the explorer and inspector behind labelled toggles and preserve their state. Give graphs an equivalent keyboard-editable rule path. Use visible focus rings, stable tab order, labelled inputs, reduced-motion preferences and recoverable drag actions. Proposed default shortcuts include `Ctrl+K` for the command palette and `Esc` to dismiss transient UI. Test against local Sway bindings and allow remapping where needed.

## Workspace patterns

| Workspace | Main controls and evidence |
|---|---|
| Market Explorer | Dataset library, instrument and timeframe, chart, range controls, download manager, data quality inspector and indicator playground |
| Strategy Studio | Template picker, rules/graph/source editors, problems panel, parameter inspector, revision history and signal preview |
| Results and Analytics | Summary and benchmark, linked equity and drawdown, trade list, regime and cost breakdowns, metric formulas, decision inspector and export |
| Experiment Lab | Configuration, budgets and validation splits, command centre, trial history, heatmaps, Pareto frontier, candidate pinning and comparison |
| Replay and Scenario Lab | Time controls, breakpoint or step choice, simulated order entry, scenario seed and assumptions, trace inspector, bookmarks and branch action |
| Portfolio Lab | Instrument and strategy allocation, shared/isolated capital, portfolio equity, contributions, correlations, exposure and risk events |
| AI and Notes | Independent mentor and collaborator conversations, selected context preview, source links, proposals, notes and research history |
| Research Canvas | Linked research objects, arrange/group, selection inspector, open original and portable export |

## Flows and response states

- Market exploration starts with an existing snapshot or a public download/import. Keep coverage, data source, gaps and completeness visible. Link a candle to a component preview or replay without requiring a saved project.
- Strategy editing validates as changes are made. Keep draft errors visible in both editor and inspector. Save a new immutable revision before a durable run. When editing Python, show the approved-code boundary and required inputs.
- Before submit, show dataset versions, period, capital, fees, fill timing and engine. Surface compatibility errors beside the intended engine. Offer explicit run actions and cancellation. Show queue state even if users navigate away.
- From results, drill down from metric to contributing trades to decision and market observation. Keep cursor and selection in sync, with table navigation and direct IDs for offline sources. Mark approximate execution and unavailable metrics visibly.
- Provide distinct UI for empty, loading, partial, offline, cancelled and failed states. Explain what persisted and how to resume or retry. Keep a readable diagnostic ID available.
- AI context follows explicit user selection. Show actual source objects and recipient before sending new research context. Suggestions can be reviewed as drafts and applied deliberately.

Verify layout, window state, keyboard traversal, scaling, chart performance and failure recovery on the target display and compositor. See [P0-02 through P0-05](validation/PLAN.md#p0-02--tauri-and-wayland).

# Quanta UI and UX

Design a keyboard-friendly, information-dense desktop workstation that remains usable in a narrow Sway tile. Use the default **Nord Research** theme with dark polar-night surfaces, cool cyan/blue accents and a neutral high-contrast text scale. Start from a small token set for surface elevation, typography, borders, focus, chart colours and state. Pair status colours with text or symbols. Use tabular numbers for time, prices and financial metrics. Offer readable contrast and user-controlled density.

## Nord Research tokens

Import `@quanta/desktop/tokens.css` from the desktop entry point. The [stylesheet](../apps/desktop/src/styles/tokens.css) defines the default palette at the root and supports explicit `data-theme="nord-research"` scopes. Components use semantic `--quanta-*` properties.

| Role | Use |
|---|---|
| Surfaces and text | Use canvas, panel and raised tokens for elevation, plus hover and selected surfaces for interaction. Use the control border where a boundary conveys meaning. The subtle border and chart grid serve as decoration. |
| Focus and state | Use the focus ring, width and offset on keyboard focus. Pair success, warning, danger and information colours with a label or icon. Use the accent text token on accent buttons. |
| Typography | Use the system UI and monospace stacks and the shared type scale. Apply the numeric variant to aligned prices, times and metrics. |
| Spacing and density | Reuse the spacing and radius scale. Comfortable density uses 32 px controls and rows at the default root size. Compact density uses 28 px. Set `data-density="compact"` or `data-density="comfortable"` on the target scope. |
| Charts and motion | Use separate price direction, series, grid and axis colours. Pair price direction and series with symbols, line styles or labels. The duration tokens resolve to zero when the user prefers reduced motion. |

Open the [browser fixture](../apps/desktop/tests/tokens.html) in a local browser. It checks computed styles and reports the minimum contrast across the tested pairs. The [P1-04 results](validation/PHASE-1.md#p1-04--nord-research-tokens) record the browser and compositor checks.

## Research Command Centre

Open **Research Command Centre** from Review’s Explorer or the command palette. It shows recent job counts, worker controls, reusable templates, and lineage. **Configure experiment** opens Results. Selecting a replay or study from the centre opens its saved result in the Results document. Both documents use one queue poll while Review is open.

## Appearance settings

Open **Settings** in the desktop header to change **Theme** or **Density**. A fresh profile uses **Nord Research** with **Comfortable** density. **Nord Research Light** uses light Snow Storm surfaces. **Compact** reduces control and dock tab heights to 28 px at the default root size, from 32 px in Comfortable. Both themes follow the system reduced-motion preference.

Changes apply immediately across the desktop and save to the local Quanta profile. Restarting restores the saved appearance. **Reset appearance** restores Nord Research and Comfortable while preserving open documents and pane arrangements. Unrecognised values fall back to the default for that setting. If saving fails, the selected appearance remains in effect for the current session and Settings reports the failure.

The [appearance model](../apps/desktop/src/appearance/settings.ts) owns the versioned local preferences. The browser token fixture accepts `?theme=light` to check the light palette. [Appearance verification](validation/PHASE-1.md#p1-09--settings-and-theme-management)

## Shared controls

Import the controls from `@quanta/desktop/ui` and load `@quanta/desktop/tokens.css` and `@quanta/desktop/controls.css`.

| Component | Behavior |
|---|---|
| `Button` | Native button with primary and secondary treatments. Use `disabled` for unavailable actions. A busy button keeps focus and suppresses repeated activation and form submission. |
| `TextField` | Visible label and optional hint and error text. The input references descriptions and exposes its invalid state. |
| `CheckboxField` | Native checkbox and clickable label, with Space activation and standard change events. |
| `StatusMessage` | Visible status text with a semantic tone. Updates are polite by default. Set `urgent` for an alert. |
| `Panel` | Token-styled section with a visible heading and a matching accessible name. |

Keep controls in document order. Use the shared focus ring and preserve the native key behavior. [Verification fixture](../apps/desktop/tests/components/index.html) · [P1-05 results](validation/PHASE-1.md#p1-05--shared-ui-components)

## Production desktop shell

P1-06 provides a native Quanta window with a workspace landmark, empty research state and an About disclosure. The skip link comes first in keyboard order and moves focus to the workspace. The About button opens and closes its panel using the native button keys. The shell wraps its header and content in a narrow tile.

Use the [production launch commands](../README.md#build-and-launch-quanta).

## Workspace and document navigation

Use the Workspace selector to switch between Research and Review. Explorer opens the views available in that workspace. Opening an already open document selects its tab. Inspector shows the selected view and its stable ID. The current views provide empty states for Market Explorer, Strategy Studio and Results.

Use Tab to enter the document tab list. Left and Right select adjacent tabs, Home and End select the first or last tab, and Delete closes the focused tab. Close also closes the active document. When a selected tab closes, focus moves to its neighbour or to the empty-document message. Open tabs and the active tab are remembered for each workspace.

Workspace IDs, document IDs and the three panel IDs are defined in the [navigation model](../apps/desktop/src/workspace/navigation.ts). They belong to the view definitions and remain stable across switching, closing, reopening and restart. The app stores IDs in a versioned local snapshot. An invalid snapshot restores default navigation.

## Dockable panels

Drag Explorer, Documents or Inspector by its pane tab. Drop onto another tab strip to join or reorder tabs, or drop near a pane edge to make a split. Drag the splitter to resize neighbours. The Active pane selector, Maximise pane and Restore pane controls are keyboard accessible.

Each workspace remembers its own pane order, split sizes and active pane. Reset layout restores the default for the current window width and preserves open document tabs and the selected document. A narrow default uses a single tab group. Maximisation is temporary. An invalid snapshot falls back to the default and displays a notice. Native detached windows are outside this checkpoint.

Pane layout snapshots are separate from navigation, and restored tabs use the [fixed pane catalog](../apps/desktop/src/workspace/layout.ts) for identity and presentation. [Docking verification](validation/PHASE-1.md#p1-08--dockable-panels)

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

When width is constrained, prioritise the active document. Put the explorer and inspector behind labelled toggles and preserve their state. Give graphs an equivalent keyboard-editable rule path. Use visible focus rings, stable tab order, labelled inputs, reduced-motion preferences and recoverable drag actions. Press `Ctrl+K` or choose **Commands** to find workspace, document and application actions. Type a search, use the arrow keys to select a result, and press `Enter` to run it. `Esc` dismisses the palette and returns focus to its previous control.

## Recovering from a desktop failure

Dismiss an unexpected operation notice and retry the action. If the workspace view fails, choose **Restore workspace** to remount it with the current navigation and appearance. The desktop can attach a local ID for the corresponding event in **Diagnostics → Recent diagnostics**. [Recovery validation](validation/PHASE-1.md#p1-15--global-error-recovery)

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

In **Strategy Studio → Python**, edit either Python entry point in Monaco. **Check syntax** uses the local compiler to show line and column problems or the source and dependency digests. **Save Python draft** saves the buffer in the current profile. Approval is a separate owner action. [Python execution and approval](STRATEGY-FRAMEWORK.md#run-approved-source)

On the Linux desktop, **Edit in Neovim** opens the current Python buffer in Foot. Saving in Neovim brings the edit into Studio. If both editors changed, choose **Use external version** or **Keep Studio version** before saving the Studio draft. Closing the external terminal or Quanta cleans up the scratch file.

Use **Publish revision** in Rules or Graph to preserve a structured strategy. The Python tab's **Programmatic strategy revisions** section publishes the source and manifest. **Load into editor** opens a selected version as a working copy. In Results, **Published strategy revision** selects the immutable version for replay.

In the Python tab, open **Python component revisions** to publish the current source with a component manifest or reopen a previously published component. In Rules or Graph, choose the exact component ID and version to add it to the strategy.

Select a published revision and open **Branch and lineage** to inspect its ancestors. **Branch from revision** opens a working copy with the new strategy ID and pins the selected version as its parent. **Load into editor** continues the selected strategy under its existing ID.

Use **New strategy** to open the optional wizard. Choose Rules and Graph or Python, supply an ID and starter settings, then review the draft. **Create draft** opens it in Studio. The normal save and publish controls remain available.

Select a component in Rules or Graph and expand **Component behavior** to see its output type, calculation, example and limits. Python components also show their declared data grant.

The docked Inspector follows the active document. It shows a verified open dataset, the component selected in Rules or Graph, or a verified backtest result. When a document has no selected research object, the Inspector shows that document's identity.

Open **Signal preview** for the selected component, choose a historical dataset and run the preview. Use the timeline or the observation slider to read exact inputs and outputs at a completed candle, and use the page controls to move through the available preview.

After opening a verified result, expand **Signal decisions** and filter by order outcome. Select an observation time to inspect its candle, decision and settlement details in the docked Inspector.

Expand **Strategy verification** in Rules, Graph or Python and choose **Run preflight** to see the compiler revision, minimum contiguous history and runtime approval status. The graph report also identifies components outside the entry and exit paths.

Open **Templates** to review a starter's rules and warm-up, choose a strategy ID and clone the definition into Studio. Publishing the copy retains the original template and version.

# Quanta decisions

Each entry records its source and status. Add dates, evidence links and consequences when changing a decision. User instructions and verified decisions take priority over candidate defaults.

| ID | Status | Decision and consequence |
|---|---|---|
| D-01 | Product direction from source | Personal, Linux-exclusive, local-first desktop research. Arch/Sway is the target. Cryptocurrency and simulation come first. |
| D-02 | User instruction | Git is local only. Preserve existing work and use local checkpoints. A project remote or push requires a subsequent user request. |
| D-03 | User instruction | Development delegation uses exactly `opencode run --agent build "$TASK_PROMPT"`. The user's OpenCode configuration controls provider, model and reasoning. Any earlier proposed overrides or routing profiles are superseded. |
| D-04 | Product direction from source | Quanta uses direct OpenCode Go access for its optional runtime AI. CLI delegation and application provider settings have independent boundaries. |
| D-05 | Candidate from source | Tauri/Rust and React/TypeScript, Dockview, Lightweight Charts, ECharts, React Flow and Monaco. Confirm together on real WebKitGTK/Wayland. |
| D-06 | Candidate from source | Python research runtime and isolated workers. SQLite catalog, Parquet artifacts and DuckDB reads. Choose local transport and packaging after the spikes. |
| D-07 | Product direction from source | Event-driven engine is the correctness reference. Ship it ahead of the production fast engine. Fast support needs explicit compatibility and parity evidence. |
| D-08 | Product direction from source | Rules and graphs share one versioned representation, with optional Python components and a programmatic path. |
| D-09 | Product direction from source | Nord Research is the default theme. The mentor ships early and assistance remains opt-in. |
| D-10 | Plan from source | Phase 0 is an integrated Quanta Lab prototype with fourteen investigations. Production follows the validation gate. |
| D-11 | Proposed handoff defaults | Suggested paths, bounded IPC envelope and publication sequence, concrete simulation fixture/timing policies, and example UI shortcuts give the prototype a starting point. Validate or amend during the owning task. |
| D-12 | Reconstructed plan | The available chat truncates the long specification and Phase 0 ending, and the roadmap during Phase 9. P9-06 onward, P10/P11 details and the completed exit gate consolidate visible milestones with proposed detail. |
| D-13 | Implementation choices pending | Select the initial public spot exchange by coverage, rate behavior and verified availability. Decide the transport, Python distribution, detached-window approach, and supported provider capabilities using P0 evidence. |
| D-14 | Implementation choices pending | Set precision, cross-engine tolerance, final cost and intrabar conventions, and deployment distributions using independent fixtures and measured target-machine evidence. |
| D-15 | Prototype choice, 7 December 2026 | Quanta Lab starts with one Tauri 2 window and an embedded HTML page. Use the installed stable Rust toolchain explicitly and lock dependencies with Cargo. Direct Cargo builds enable Tauri's custom protocol and use an RGBA PNG for the Linux window icon. [P0-01](validation/RESULTS.md#p0-01--development-environment) confirms the launch. React/TypeScript and compositor interaction checks follow in P0-02. |
| D-16 | Prototype choice, 7 December 2026 | Build locked React and TypeScript assets with pnpm and Vite, then embed them with Tauri. Native clipboard shortcuts and the WebKitGTK file input use standard controls. Grant only the fullscreen setter to the main window. Use separate enter and exit actions because the Linux getter tracks the app's last request, and watch media-query changes for the effective WebKitGTK device pixel ratio. [P0-02 evidence](validation/RESULTS.md#p0-02--tauri-and-wayland) |
| D-17 | Task-specific user instruction, 7 December 2026 | For P0-03 delegation, use exactly `opencode run --agent build --model opencode-go/kimi-k3.1-pro "$TASK_PROMPT"`. This takes precedence over the baseline invocation in D-03 for this task. The user's existing OpenCode configuration supplies the remaining settings. |
| D-18 | Validated prototype choice, 7 December 2026 | Use Dockview's pointer strategy for in-window docking and a versioned local layout restricted to the four prototype panels. Detach the Inspector through a fixed Tauri window backed by revisioned Rust selection state. The dock slot remains in the layout and the Inspector starts docked on restart. [P0-03 evidence](validation/RESULTS.md#p0-03--dockable-workspace) |

The original source is the [Trading Bot Concept chat](chatgpt-conversation://6b1610ba-d444-83eb-8f17-8c72e179e95a). The [roadmap](ROADMAP.md) and [validation plan](validation/PLAN.md) identify phase gates and where to record evidence.

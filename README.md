# Quanta

Quanta is a personal quantitative research workstation for Arch Linux and Sway. It brings historical cryptocurrency data, strategy authoring, reproducible simulation, optimisation, analysis and optional AI assistance into a local-first Linux desktop application.

Phase 0 tests the architecture on the target machine using a single integrated prototype called **Quanta Lab**. Its Dockview workspace saves and restores the dock layout and can detach one native Inspector on Arch/Sway. See [current status](STATUS.md), [build and launch commands](docs/validation/RESULTS.md#p0-02--tauri-and-wayland) and [docking evidence](docs/validation/RESULTS.md#p0-03--dockable-workspace).

## Start in ChatGPT Desktop

1. Extract the ZIP. Open the folder containing this README as the local workspace for a Codex chat in the same ChatGPT project. If that directory is already the intended Quanta folder, place the extracted contents directly in it so `AGENTS.md` is at the workspace root.
2. Paste the launch prompt from [CODEX-BOOTSTRAP.md](prompts/CODEX-BOOTSTRAP.md), or tell Codex to read that file and begin Phase 0. The extracted files supply the project context. The original chat and ZIP upload are optional once Codex can read the files.
3. Codex inspects the folder and tools, initialises project Git locally where appropriate, and starts `P0-01`. Git uses local commits only. Development delegation uses the user's own OpenCode configuration.

## Project documents

| Document | What it covers |
|---|---|
| [Agent instructions](AGENTS.md) | Repository rules and verification responsibilities |
| [Status](STATUS.md), [tasks](TASKS.md), [changelog](CHANGELOG.md) | Work state, active handoff and changes |
| [Full specification](docs/SPECIFICATION.md) | Product scope, workflows, requirements and acceptance |
| [Architecture](docs/ARCHITECTURE.md), [decisions](docs/DECISIONS.md) | Boundaries, contracts, candidate stack and open decisions |
| [UI and UX](docs/UI-UX.md) | Nord Research, workspaces, interactions and inspection |
| [Research engine](docs/RESEARCH-ENGINE.md), [strategy framework](docs/STRATEGY-FRAMEWORK.md) | Data, simulation, reproducibility and strategy contracts |
| [AI integration](docs/AI-INTEGRATION.md), [delegation](docs/DELEGATION.md) | In-app OpenCode Go and the development workflow |
| [Testing](docs/TESTING.md), [security](docs/SECURITY.md) | Verification, access boundaries and privacy |
| [Roadmap](docs/ROADMAP.md), [implementation backlog](docs/IMPLEMENTATION-BACKLOG.md) | Phase gates, milestones and task IDs |
| [Validation plan](docs/validation/PLAN.md) | Fourteen investigations, evidence and Phase 0 exit criteria |

The product scope and roadmap come from the [Trading Bot Concept chat](chatgpt-conversation://6b1610ba-d444-83eb-8f17-8c72e179e95a). The accessible copy ends partway through the specification, Phase 0 report outline and Phase 9 roadmap. Reconstructed roadmap items and proposed implementation defaults are identified in [the decision log](docs/DECISIONS.md).

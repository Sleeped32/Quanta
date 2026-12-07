# Quanta

Quanta is a personal quantitative research workstation for Arch Linux and Sway. It brings historical cryptocurrency data, strategy authoring, reproducible simulation, optimisation, analysis and optional AI assistance into a local-first Linux desktop application.

Phase 1 has started the application foundation. Phase 0 validated the architecture on the target machine using **Quanta Lab**, an integrated Arch/Sway prototype with a restorable Dockview layout, a native Inspector window and linked financial and analytical charts. [Current status](STATUS.md) · [Build and launch commands](HANDOFF.md#build-and-test) · [Validation results](docs/validation/RESULTS.md)

## Production monorepo

The pnpm workspace contains `@quanta/desktop` in [apps/desktop](apps/desktop) and `@quanta/contracts` in [packages/contracts](packages/contracts). The native host crate is in [apps/desktop/src-tauri](apps/desktop/src-tauri). The Python source package is in [research/src/quanta_research](research/src/quanta_research). [Ownership and layout](docs/ARCHITECTURE.md#working-layout)

Run these scaffold checks from the repository root.

```sh
pnpm list --recursive --depth -1
cargo +stable check --offline --manifest-path apps/desktop/src-tauri/Cargo.toml
PYTHONPATH=research/src python -B -c 'import quanta_research; print(quanta_research.__file__)'
```

Cargo creates a local production lockfile on the first check. The [Phase 1 backlog](docs/IMPLEMENTATION-BACKLOG.md#phase-1--application-foundation) tracks committed production lockfiles, shared contracts and the desktop shell.

Quanta Lab has its own pnpm workspace and lockfile in `prototypes/quanta-lab/`. Use the [handoff](HANDOFF.md#build-and-test) for its build and launch commands.

## Start in ChatGPT Desktop

1. Open the existing Quanta checkout as the local workspace for a fresh Codex chat.
2. Give Codex the [launch prompt](prompts/CODEX-BOOTSTRAP.md) and have it read the [handoff](HANDOFF.md). The checkout contains the context and evidence for resuming at the current task.
3. Codex works directly and publishes verified checkpoints to `origin/main` using the [repository workflow](AGENTS.md).

## Project documents

| Document | What it covers |
|---|---|
| [Agent instructions](AGENTS.md) | Repository rules and verification responsibilities |
| [Handoff](HANDOFF.md), [status](STATUS.md), [tasks](TASKS.md), [changelog](CHANGELOG.md) | Resume context, work state and changes |
| [Full specification](docs/SPECIFICATION.md) | Product scope, workflows, requirements and acceptance |
| [Architecture](docs/ARCHITECTURE.md), [decisions](docs/DECISIONS.md) | Boundaries, contracts, candidate stack and open decisions |
| [UI and UX](docs/UI-UX.md) | Nord Research, workspaces, interactions and inspection |
| [Research engine](docs/RESEARCH-ENGINE.md), [strategy framework](docs/STRATEGY-FRAMEWORK.md) | Data, simulation, reproducibility and strategy contracts |
| [AI integration](docs/AI-INTEGRATION.md), [delegation](docs/DELEGATION.md) | In-app OpenCode Go and the development workflow |
| [Testing](docs/TESTING.md), [security](docs/SECURITY.md) | Verification, access boundaries and privacy |
| [Roadmap](docs/ROADMAP.md), [implementation backlog](docs/IMPLEMENTATION-BACKLOG.md) | Phase gates, milestones and task IDs |
| [Validation plan](docs/validation/PLAN.md) | Fourteen investigations, evidence and Phase 0 exit criteria |

The product scope and roadmap come from the [Trading Bot Concept chat](chatgpt-conversation://6b1610ba-d444-83eb-8f17-8c72e179e95a). The accessible copy ends partway through the specification, Phase 0 report outline and Phase 9 roadmap. Reconstructed roadmap items and proposed implementation defaults are identified in [the decision log](docs/DECISIONS.md).

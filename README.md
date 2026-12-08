# Quanta

Quanta is a personal quantitative research workstation for Arch Linux and Sway. It brings historical cryptocurrency data, strategy authoring, reproducible simulation, optimisation, analysis and optional AI assistance into a local-first Linux desktop application.

Experiment Lab is complete through P6-28. Interactive Laboratories is the active milestone, with Historical Replay and manual simulated spot trading available in Research. [Current status](STATUS.md) · [Market data contract](docs/RESEARCH-ENGINE.md#production-v1-market-data-contract) · [Build and launch](#build-and-launch-quanta)

Phase 0 validated the architecture on the target machine using **Quanta Lab**, an integrated Arch/Sway prototype with a restorable Dockview layout, a native Inspector window and linked financial and analytical charts. [Quanta Lab results](docs/validation/RESULTS.md)

## Production monorepo

The pnpm workspace contains `@quanta/desktop` in [apps/desktop](apps/desktop) and `@quanta/contracts` in [packages/contracts](packages/contracts). The native host crate is in [apps/desktop/src-tauri](apps/desktop/src-tauri). The Python source package is in [research/src/quanta_research](research/src/quanta_research). [Ownership and layout](docs/ARCHITECTURE.md#working-layout)

### Production dependency setup

Use pnpm 11.25.0 with Node 24.22.3+ within Node 24 or 26.13.1+ within Node 26. Use Rust 1.100 or later and uv 0.13.7 with CPython 3.14.10. Run these commands from the repository root with the toolchains already installed.

```sh
test -f pnpm-lock.yaml && pnpm install --frozen-lockfile --offline
pnpm list --recursive --depth -1
cargo +stable check --locked --offline --manifest-path apps/desktop/src-tauri/Cargo.toml
uv sync --project research --locked --offline --no-python-downloads
PYTHONPATH=research/src research/.venv/bin/python -B -c 'import quanta_research; print(quanta_research.__file__)'
```

For an intentional dependency change, update the owning manifest and refresh its lockfile with `pnpm install --lockfile-only --no-frozen-lockfile`, `cargo +stable check --manifest-path apps/desktop/src-tauri/Cargo.toml`, or `uv lock --project research`. Review and commit the manifest and lockfile together, then rerun the locked checks. Once dependencies are added, populate the relevant caches before running offline.

Quanta Lab has its own pnpm workspace and lockfile in `prototypes/quanta-lab/`. Use the [handoff](HANDOFF.md#build-and-test) for its build and launch commands.

### Shared contract checks

After production dependency setup, run the cross-language checks from the repository root.

```sh
pnpm --filter @quanta/contracts run typecheck
pnpm --filter @quanta/contracts test
cargo +stable test --locked --offline --manifest-path apps/desktop/src-tauri/Cargo.toml
PYTHONPATH=research/src research/.venv/bin/python -B -m unittest discover -s research/tests
```

Each contract uses a common fixture set across the three languages. [Production v1 message contract](docs/LOCAL-IPC.md#production-v1-message-contract) · [Market data validation](docs/validation/PHASE-2.md#p2-01--instrument-and-market-data-contract)

The desktop package also exports the [Nord Research tokens](docs/UI-UX.md#nord-research-tokens) for the production UI.

### Shared UI checks

Run `pnpm --filter @quanta/desktop run typecheck` and `pnpm --filter @quanta/desktop run build:components`. Serve `apps/desktop/.component-fixture/` over loopback to open the [shared controls fixture](docs/UI-UX.md#shared-controls). Use Tab and Shift+Tab to traverse the controls, Enter to submit once, and Space to toggle the checkbox. Editing the workspace name clears the error when the field becomes valid.

### Build and launch Quanta

From the repository root, run the [production dependency setup](#production-dependency-setup), then build the frontend and native shell. Run the binary in an Arch/Sway session with the Tauri and WebKitGTK system dependencies installed.

```sh
pnpm --filter @quanta/desktop run build:native
QUANTA_PYTHON="$PWD/research/.venv/bin/python" ./apps/desktop/src-tauri/target/debug/quanta
```

The production build embeds the assets in `apps/desktop/dist/`. Use `pnpm --filter @quanta/desktop run build` for the frontend alone. Cargo's `desktop` feature enables the native window and its asset build. [Shell design](docs/UI-UX.md#production-desktop-shell)

Open **Diagnostics** to check or restart the local Python process. The workspace is available when the interpreter is unconfigured or fails. [Runtime setup](docs/PYTHON-RUNTIME.md#production-desktop)

Use **Jobs** for the synthetic Python sample and **Mentor** for optional OpenCode Go assistance with GLM-5.3. [Job lifecycle](docs/WORKER-LIFECYCLE.md#production-sample-queue) · [Mentor setup](docs/AI-INTEGRATION.md#production-trading-mentor)

Use **Settings** in the desktop header to change the theme or density. Run `pnpm --filter @quanta/desktop test` for appearance, navigation and layout persistence checks. [Appearance settings](docs/UI-UX.md#appearance-settings) · [Workspace navigation](docs/UI-UX.md#workspace-and-document-navigation) · [Dockable panels](docs/UI-UX.md#dockable-panels)

## Verify the foundation

Run `./scripts/check-foundation.sh` for the offline regression suite. Add `--native` for a disposable Sway profile that checks the workspace, job queue and loopback mentor across a full restart. [Tools and evidence](docs/TESTING.md#foundation-regression-gate)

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
| [Foundation evidence](docs/validation/PHASE-1.md), [Market Explorer validation](docs/validation/PHASE-2.md), [Experiment Lab verification](docs/validation/PHASE-6.md), [Interactive Laboratories verification](docs/validation/PHASE-7.md) | Production milestone checks and evidence |
| [Validation plan](docs/validation/PLAN.md) | Fourteen investigations, evidence and Phase 0 exit criteria |

The product scope and roadmap come from the [Trading Bot Concept chat](chatgpt-conversation://6b1610ba-d444-83eb-8f17-8c72e179e95a). The accessible copy ends partway through the specification, Phase 0 report outline and Phase 9 roadmap. Reconstructed roadmap items and proposed implementation defaults are identified in [the decision log](docs/DECISIONS.md).

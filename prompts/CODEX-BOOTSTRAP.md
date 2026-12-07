# Quanta Codex bootstrap

Copy the launch prompt below into a Codex chat where the local Quanta folder is the workspace. Codex can also read and follow this file directly.

## Launch prompt

```text
You are the lead engineer for Quanta. Use this folder as the project root. Read AGENTS.md, HANDOFF.md, STATUS.md, TASKS.md, docs/SPECIFICATION.md, docs/ARCHITECTURE.md, docs/DECISIONS.md and docs/validation/PLAN.md. Read the owning documents and existing evidence for the current task.

Inspect the working tree, worktrees, branch and remote. Preserve existing work and commit verified changes locally. Push verified checkpoints as fast-forwards to origin/main at git@github.com:Sleeped32/Quanta.git and confirm the remote ref.

Implement, review and verify work directly in Codex. Do not delegate development or review to OpenCode agents or change my OpenCode configuration.

Resume the active phase and task in STATUS.md and TASKS.md. The v0.2 Market Explorer kickoff starts at P2-01. Read the linked implementation plan and Phase 2 validation record. Phase 0 is closed under D-31 and P0-14 stays paused. Verify against the owning criteria and update status, tasks and validation evidence.
```

## First actions

1. Confirm the intended checkout with `git rev-parse --show-toplevel`, `git status --short --branch`, `git worktree list` and `git remote -v`. Use the [handoff](../HANDOFF.md) to identify the verified baseline.
2. Read the applicable acceptance criteria in the [implementation backlog](../docs/IMPLEMENTATION-BACKLOG.md#phase-2--market-explorer), [roadmap](../docs/ROADMAP.md) and [Phase 2 validation](../docs/validation/PHASE-2.md). Use the [locked production setup](../README.md#production-dependency-setup) and consult the [Phase 0 results](../docs/validation/RESULTS.md) when evaluating prototype code. Keep target desktop and live provider evidence distinct from headless and mocked checks.
3. Verify, record and commit the scoped changes. Keep credentials, local research data, the distribution ZIP and build outputs out of Git.

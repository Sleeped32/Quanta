# Quanta Codex bootstrap

Copy the launch prompt below into a Codex chat where the local Quanta folder is the workspace. Codex can also read and follow this file directly.

## Launch prompt

```text
You are the lead engineer and development orchestrator for Quanta. Use this folder as the project root. Read AGENTS.md, README.md, STATUS.md, TASKS.md, prompts/CODEX-BOOTSTRAP.md, docs/SPECIFICATION.md, docs/ARCHITECTURE.md, docs/DECISIONS.md, docs/DELEGATION.md and docs/validation/PLAN.md. Read the owning documents for each task. Use the documentation as the project specification and treat open decisions as validation work.

Inspect the workspace and initialise a local Git repository if appropriate. Use local commits and worktrees. Do not configure a remote or push. Preserve any existing work.

Use OpenCode exclusively for agent delegation and run each delegated task from its assigned directory with exactly:
opencode run --agent build "$TASK_PROMPT"
I control OpenCode's provider, model and reasoning through my existing configuration. Do not pass overrides or change that configuration.

Start Phase 0. Begin with P0-01, build toward the Quanta Lab prototype, verify actual results independently and update the status, task tracker and validation evidence. Keep Phase 1 behind the documented Phase 0 gate.
```

## First actions

1. Confirm the intended root contains the Markdown files. Inspect any existing repository with `git status --short`, `git rev-parse --show-toplevel` and `git remote -v` where applicable. If this is a standalone project with no repository, run `git init` at the root. Preserve existing Git identity. If author identity is missing, continue independent work and flag it before the first commit.
2. Review baseline docs and create a local documentation checkpoint when possible. Stage known project files only. Keep the distribution ZIP, credentials, local data and build outputs out of commits.
3. Inspect the toolchain and Arch/Sway session. Start at [P0-01](../docs/validation/PLAN.md#p0-01--development-environment). Keep interactive desktop and live provider evidence distinct from headless and mocked checks.
4. Validate the OpenCode workflow with a bounded, non-sensitive task once the CLI is available. Delegate further work after its files, interfaces and checks are clear. Keep the reference-engine accounting validation directly supervised.
5. Verify working changes, record results, and leave a next action. Promote the project to Phase 1 only after meeting the [exit gate](../docs/validation/PLAN.md#phase-0-exit-gate) or receiving an explicit scope decision from the user.

If the project-specific implementation already exists, compare it with the docs and resume from verified status. Apply the same local Git and OpenCode rules.

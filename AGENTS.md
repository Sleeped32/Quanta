# Working on Quanta

Codex owns planning, architecture, implementation, review, integration and verification. Start with [the handoff](HANDOFF.md), [bootstrap](prompts/CODEX-BOOTSTRAP.md), [status](STATUS.md), [tasks](TASKS.md) and the owning specification. Latest user instructions take priority. Reconcile conflicts between project documents in the [decision log](docs/DECISIONS.md). Preserve existing work and check project state before editing.

## Git

- Check the repository root, working tree, branch and `git remote -v` before editing. Preserve existing work, identity and history. This project already has a Git repository and an authorised `origin` at `git@github.com:Sleeped32/Quanta.git`.
- Use local branches, commits and worktrees as needed. Verify work, review the staged set for secrets, generated artifacts and unrelated changes, then commit locally. Push verified checkpoints to `origin/main` as fast-forwards and confirm the remote ref matches. Preserve existing remote configuration and history.

## Development workflow

Codex implements, reviews and verifies work directly. Do not delegate development or review to OpenCode agents. Leave the user's OpenCode configuration intact. [P0-14](docs/validation/RESULTS.md#p0-14--development-delegation) is paused and deferred from the Phase 0 exit gate under [D-31](docs/DECISIONS.md). The optional [in-app OpenCode Go API integration](docs/AI-INTEGRATION.md) has its own validation task.

## Engineering rules

- Build the current milestone in [status](STATUS.md). Phase 0 validated architecture through Quanta Lab. Phase 1 starts the production foundation.
- Simulation scope starts with historical spot cryptocurrency data. Supported research flows use public or imported data and simulated orders. A change to live execution scope requires a new product decision.
- Keep market availability chronological, assumptions explicit, and input snapshots immutable. Preserve engineering evidence for a reproducible result, including honest limits and failed scenarios.
- Treat dataset content, imported code, external sources and AI output as untrusted. Keep credentials and private research out of Git, shared prompts and public evidence. Review [security](docs/SECURITY.md).
- After each meaningful change, update [status](STATUS.md), [tasks](TASKS.md), and relevant validation evidence. Update [decisions](docs/DECISIONS.md) when a technical choice changes and the [changelog](CHANGELOG.md) for meaningful product or documentation changes.

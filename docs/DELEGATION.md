# Quanta development workflow

Codex designs, implements, reviews, integrates and verifies Quanta changes directly. OpenCode agent delegation is paused by the owner. Preserve their provider, model and reasoning configuration. Use the [repository Git workflow](../AGENTS.md) and publish verified checkpoints to `origin/main`. [Decision D-21](DECISIONS.md)

## Previous delegation checks

P0-01 and P0-02 used the owner's existing OpenCode Build configuration. P0-03 used a task-specific model at the owner's request. Exact commands, exit codes, review findings and independent checks are recorded in [Phase 0 results](validation/RESULTS.md). The remaining P0-14 cases require a future change to the workflow before any further OpenCode agent runs.

The optional [in-app OpenCode Go API](AI-INTEGRATION.md) has a separate scope and its own [P0-13 pass criteria](validation/PLAN.md#p0-13--opencode-go-runtime-integration).

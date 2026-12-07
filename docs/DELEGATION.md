# Quanta development workflow

Codex designs, implements, reviews, integrates and verifies Quanta changes directly. OpenCode agent delegation is paused by the owner. Preserve their provider, model and reasoning configuration. Use the [repository Git workflow](../AGENTS.md) and publish verified checkpoints to `origin/main`. [Decision D-21](DECISIONS.md)

## Previous delegation checks

P0-01 and P0-02 used the owner's existing OpenCode Build configuration. P0-03 used a task-specific model at the owner's request. [P0-14 results](validation/RESULTS.md#p0-14--development-delegation) preserve commands, exit codes, review findings and independent checks. P0-14 is paused and deferred from the Phase 0 exit gate under [D-31](DECISIONS.md). Further OpenCode agent runs require explicit owner reauthorisation.

The optional [in-app OpenCode Go API](AI-INTEGRATION.md) has a separate scope and its own [P0-13 pass criteria](validation/PLAN.md#p0-13--opencode-go-runtime-integration).

# Codex and OpenCode delegation

Codex is responsible for task design, architecture and review. OpenCode's Build agent can implement, test or review a bounded task. The user controls the OpenCode provider, model and reasoning settings through their existing configuration. The Quanta application uses a separate OpenCode Go integration.

## Invocation

Run from the assigned working directory and use this exact invocation for every delegated run.

```bash
opencode run --agent build "$TASK_PROMPT"
```

Set `TASK_PROMPT` to the task text in the shell, keep it quoted and pass it as one argument. A quoted here-document can load multi-line text without expansion. Use the shell's working directory to choose the checkout. Keep the invocation flag-for-flag, with the user's OpenCode configuration intact. CLI discovery such as `opencode --version` and `opencode run --help` is permitted for P0-14. See [OpenCode CLI documentation](https://opencode.ai/docs/cli/commands).

## Task brief

Each prompt gives the agent the task ID, branch/worktree context, outcome, allowed edit paths, read-only references, existing contracts, validation commands, success criteria and expected report. Include the local Git rule and whether local commits are permitted. Give review tasks read-only scope and request findings with file and line references. Include only necessary project content and synthetic or public fixtures.

Codex establishes shared contracts first. For changes with concurrent file ownership, use distinct local worktrees or sequence the work. Each worker gets one isolated scope. Codex reviews all reported and unreported changes, runs the relevant verification independently, and integrates only the changes that fit the brief. Run combined tests after integrating dependent work.

## Failure and evidence

Capture an exit status and sanitized summary. Verify changed paths and test outcomes even when the job reports success. On interruption, inspect modified and untracked files before deciding to resume with a fresh bounded prompt, salvage verified pieces or switch to inline implementation. If the CLI or user-configured access is unavailable, document the blocked delegation check and proceed with independent work when possible. Keep provider configuration and private credentials under user control.

For P0-14, test a disposable implementation with fixtures and a separate read-only review. Exercise how missing capabilities, provider limits, failed tests, partial changes and overlapping edits are detected. Record live versus simulated cases separately. Use local worktree branches and commits throughout.

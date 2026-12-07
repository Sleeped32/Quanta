# Quanta AI integration

Quanta offers optional, user-initiated assistance. The **Trading Mentor** explains concepts, formulas and simulation assumptions with general context and opens in Phase 1. The **Research Collaborator** arrives in Phase 9 and can inspect selected research objects, explain anomalies, suggest hypotheses or experiments and prepare drafts for review. Both roles have independent settings and local conversation history. Ordinary data, simulation, analytics and exports work offline.

## Direct provider boundary

Use an application backend adapter to call OpenCode Go directly. Discover available models and probe capability behavior on the installed user account. Verify endpoint family, authentication, streaming, cancellation, conversation context, limits, model discovery, and optional reasoning and structured tool capabilities in P0-13. Handle auth, rate limit, quota, unavailable models, malformed responses, offline and interrupted streams with actionable UI messages. Keep transport specifics behind the adapter and use mock tests. Consult the official [OpenCode Go documentation](https://opencode.ai/docs/console/go/) and [model list API](https://opencode.ai/docs/console/api/models).

Model and reasoning controls here govern the **Quanta application** only, and appear where supported. Development delegation continues through the user-configured OpenCode Build agent and follows [the delegation protocol](DELEGATION.md). Keep runtime API credentials outside frontend storage and all Git or research exports. Never scrape a CLI credential store.

## Context policy and tools

Start with conversation text and explicit object selection. Show which dataset summaries, run assumptions, charts or artifacts would be transmitted. Prefer bounded summaries and local stable IDs. Resolve citations back to local objects or disclose unavailable references so an explanation can be checked. Label provider text and distinguish it from deterministic metrics and observations. Preserve the configuration, selected context identities and delivery status with the local transcript where appropriate.

Use typed, allowlisted, scoped local tools. P0-13 starts with a harmless mock catalog tool. Later read-only calls can inspect selected run metadata or metric definitions. The collaborator can propose a draft note, strategy alternative or experiment configuration. Persisting changes, running jobs or executing user code requires an explicit user action in the application. Tool results, imported research and model output are untrusted data. Keep raw prompts, responses and proposed actions out of general logs by default.

Allow stopping streaming requests. Persist partial or failed messages with status and avoid duplicate completed messages after retry. Never silently send a wider set of local context on retry. Tests cover offline use, event/stream cancellation, scoped tool calls, stale model settings, rate limits, invalid structured output and redaction. See [security](SECURITY.md).

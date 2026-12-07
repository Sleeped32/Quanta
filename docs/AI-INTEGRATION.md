# Quanta AI integration

Quanta offers optional, user-initiated assistance. The **Trading Mentor** explains concepts, formulas and simulation assumptions with general context and opens in Phase 1. The **Research Collaborator** arrives in Phase 9 and can inspect selected research objects, explain anomalies, suggest hypotheses or experiments and prepare drafts for review. Both roles have independent settings and local conversation history. Ordinary data, simulation, analytics and exports work offline.

## Direct provider boundary

Use an application backend adapter to call OpenCode Go directly. Discover available models and probe capability behavior on the installed user account. Verify endpoint family, authentication, streaming, cancellation, conversation context, limits, model discovery, and optional reasoning and structured tool capabilities in P0-13. Handle auth, rate limit, quota, unavailable models, malformed responses, offline and interrupted streams with actionable UI messages. Keep transport specifics behind the adapter and use mock tests. Consult the official [OpenCode Go documentation](https://opencode.ai/docs/console/go/) and [model list API](https://opencode.ai/docs/console/api/models).

Model and reasoning controls here govern the **Quanta application** only and appear where supported. The [development workflow](DELEGATION.md) is direct Codex execution. Keep runtime API credentials outside frontend storage and all Git or research exports. Never scrape a CLI credential store.

## Context policy and tools

Start with conversation text and explicit object selection. Show which dataset summaries, run assumptions, charts or artifacts would be transmitted. Prefer bounded summaries and local stable IDs. Resolve citations back to local objects or disclose unavailable references so an explanation can be checked. Label provider text and distinguish it from deterministic metrics and observations. Preserve the configuration, selected context identities and delivery status with the local transcript where appropriate.

Use typed, allowlisted, scoped local tools. P0-13 starts with a harmless mock catalog tool. Later read-only calls can inspect selected run metadata or metric definitions. The collaborator can propose a draft note, strategy alternative or experiment configuration. Persisting changes, running jobs or executing user code requires an explicit user action in the application. Tool results, imported research and model output are untrusted data. Keep raw prompts, responses and proposed actions out of general logs by default.

Allow stopping streaming requests. Persist partial or failed messages with status and avoid duplicate completed messages after retry. Never silently send a wider set of local context on retry. Tests cover offline use, event/stream cancellation, scoped tool calls, stale model settings, rate limits, invalid structured output and redaction. See [security](SECURITY.md).

## Production OpenCode Go adapter

Supply a Quanta-specific Go key at `${XDG_CONFIG_HOME:-$HOME/.config}/org.quanta.desktop/opencode-go.key`, or set `QUANTA_GO_KEY_FILE` to an absolute path to an owner-only file. The Rust host rejects links and group or other access. The application makes no automatic provider request at startup. Set `QUANTA_GO_MOCK_PORT` to a numeric loopback fixture port to use a dedicated synthetic key.

The selected Trading Mentor model is **GLM-5.3** (`glm-5.3`). Account eligibility applies to the selected model. [OpenCode Go models](https://opencode.ai/docs/console/go/#models) · [Adapter evidence](validation/PHASE-1.md#p1-17--opencode-go-provider-adapter)

## Production Trading Mentor

Open **Mentor**, choose **Load models**, and submit a research coding question when GLM-5.3 is available and a key is configured. Each Send includes the question and up to four completed exchanges. The checkbox adds the displayed, fixed synthetic sample job description to that request. Stop cancels the active text stream. The conversation renders as plain text. Quanta restores the 24 latest turns and the routing ID from the owner-only SQLite catalog without contacting the provider. An unfinished stream reopens as Interrupted with its last saved text. Live and loopback conversations use separate scopes. [Persistence verification](validation/PHASE-1.md#p1-19--conversation-persistence) · [Native checkpoint](validation/PHASE-1.md#p1-18--trading-mentor) · [Authenticated native check](validation/PHASE-1.md#authenticated-trading-mentor-check)

## Quanta Lab P0-13

Open **Diagnostics → OpenCode Go**. Discovery and sending each require a user action. The Rust adapter requests the Go model catalog, filters for advertised text inputs and outputs through Chat Completions, and uses the fixed Go OpenAI-compatible chat endpoint over TLS. View code receives only model capability metadata and conversation events. The backend persists a random per-conversation routing ID, sends it in the documented `x-opencode-session` header, and retains it across restarts and retries. The mock redirects this same transport to a numeric loopback port and uses a fixed fixture credential. The prototype exposes advertised reasoning efforts and structured output where applicable. [Go endpoints](https://opencode.ai/docs/console/go/) · [Catalog metadata](https://opencode.ai/docs/console/api/models)

Supply a Quanta-specific OpenCode Console key in the owner-only file at `${XDG_CONFIG_HOME:-$HOME/.config}/org.quanta.lab/opencode-go.key`, or set `QUANTA_OPENCODE_GO_KEY_FILE` to an absolute path to an owner-only regular file. Use mode 0600, keep it outside Git, and enter the credential through local tooling. The backend refuses symlinks, hardlinks and group or other permissions. The target Sway session had neither a running nor activatable Linux Secret Service. The owner-only key file is the tested fallback. Discovery can read the public catalog with no key. Sending requires the configured key and a discovered model.

The request includes the current prompt, completed conversation turns, and the fixed synthetic catalog summary only when selected. Structured mode expects a single JSON object with a nonempty `summary` string. The app treats provider text as plain text and rejects tool calls. Null tool fields and empty tool-call arrays allow the text stream to continue. It records only the presence of reasoning deltas. Stop drops the active stream. Retry reuses the last unsuccessful turn's options and same prior context. The app serializes access to the local transcript and restores an interrupted status after restart. The owner-only mock and live transcripts are separate, with a 16-turn limit per prototype conversation.

For the native loopback fixture, start the first command in one terminal and use its printed port in a second terminal. Build the app with the [handoff commands](../HANDOFF.md#build-and-test).

```sh
lab="$PWD/prototypes/quanta-lab"
python "$lab/python/verify_go_mock.py" /var/tmp/quanta-go-mock-observations.json
```

```sh
lab="$PWD/prototypes/quanta-lab"
read -r mock_port
QUANTA_GO_MOCK_PORT="$mock_port" "$lab/src-tauri/target/debug/quanta-lab"
```

Discover the model, send a message, and submit `Hold for stop` to exercise Stop and Retry. Select the synthetic summary and structured option to exercise the fixture JSON response. Run the core adapter tests with `cargo +stable test --manifest-path prototypes/quanta-lab/src-tauri/Cargo.toml --locked --offline go::tests`. For an authenticated live check, launch without the mock port and with the Quanta key file configured. Use harmless text and verify a follow-up, cancellation, model options and any account-specific failures. [Observed verification and limits](validation/RESULTS.md#p0-13--opencode-go-runtime-integration)

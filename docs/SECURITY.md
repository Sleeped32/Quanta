# Quanta security and privacy

Quanta stores personal research locally and uses public data providers and optional AI as separate outbound channels. Protect local files, user-authored Python, result integrity, credentials and availability on a single-user Linux desktop.

| Boundary | Design |
|---|---|
| React webview | Minimal Tauri capabilities and typed commands. Keep secrets private to the backend. Constrain network and local file access. Render research text and AI output safely. |
| Rust and Python | Private, bounded, versioned IPC. Use a per-user private socket or owned subprocess streams. Validate schemas, versions, message sizes, operation and caller context. |
| Files and import | Limit managed paths, verify resolved location and symlink behavior. Bound archive and input sizes and validate schema and checksums. Require an explicit file grant for paths beyond app-controlled storage. |
| Workers | Bound resources, duration and output. Use per-run storage, immutable inputs and cleanup after failure. Keep provider secrets out of worker environments. |
| Custom Python | Require approval pinned to source/dependency identity. Restrict filesystem and network through enforced OS controls and verify those controls before enabling unknown code. A separate process alone provides failure isolation. |
| Market providers | Use public historical endpoints with timeouts and rate limits. Reject inconsistent data with actionable provenance. Exchange trading credentials and live order submission are outside scope. |
| AI provider | Secure private credential storage, explicit context selection, scoped tools, redacted logs and disabled background sharing by default. |
| Local Git | Check staged content. Keep raw market dumps, private research, tokens, secrets and transient diagnostics out of source history. |

## Operational controls

Use a Linux secret store where viable and measure fallback behaviour in Phase 0. Any fallback keeps credentials in a protected local store. Do not print tokens, provider headers, private paths or full account/host identifiers in shared evidence. Treat provider and imported content as untrusted, including Markdown, tool instructions, file paths and code. Keep online requests attributable to user operations and document how cached local data is used offline.

Use pinned dependencies and lockfiles. Minimise Tauri permissions, network privileges and subprocess capabilities. Keep source review, reproducibility checks and release packaging in the milestone gate. Validate backups for catalog consistency and artifact hashes. Recovery should support a test restore into a separate directory and leave the prior data intact until the user chooses how to proceed.

## Local application diagnostics

The private journal is stored at `diagnostics/events.json` inside the app-local data directory. It retains up to 128 event codes with timestamps and local IDs. **Diagnostics → Recent diagnostics** translates codes into recovery messages. The journal has no free-text field for requests, credentials, private paths, prompts, replies or external error bodies. [Diagnostics validation](validation/PHASE-1.md#p1-14--application-logging-and-diagnostics)

## Private mentor history

Prompts, replies, delivery status and the selected synthetic-context flag stay in the owner-only SQLite application catalog. Each profile keeps distinct live and loopback scopes. A new Send sends the visible question and bounded conversation context as described in the mentor panel. Model output and private text stay out of the diagnostics journal. [Conversation validation](validation/PHASE-1.md#p1-19--conversation-persistence)

## P4-15 Approved Python on Arch Linux

Approval snapshots the UTF-8 source by its reviewed SHA-256 in the private market data root. The current runtime accepts one dependency identity for the Quanta CPython 3.14.10 standard-library profile. The worker checks both digests and verifies its isolation before replay. Edits require approval of the new digest. Revocation applies to subsequent experiments. A running experiment retains its approved snapshot.

Each call starts a fresh unprivileged Bubblewrap sandbox with separate user, mount, PID, network and IPC namespaces. Read-only mounts expose the selected system interpreter, standard library and runtime libraries. System site-packages are masked. The sandbox receives code and a bounded data grant on standard input. Seccomp blocks socket and process creation, exec, namespace changes, keyring access and other indirect system entry points. The launcher clears inherited environment variables and closes ambient file descriptors. It enforces CPU, address-space, file-size and wall-time limits and discards child stderr. Only a bounded JSON reply reaches the research worker, which validates the output before applying it. Failed workers cannot publish experiment results.

The verified profile targets x86-64 Arch Linux with the pinned CPython, Bubblewrap and libseccomp paths. Sandbox setup fails closed. One process per call gives fresh module state and adds startup cost. Keep research functions deterministic by using their supplied data and parameters.

## Security acceptance

Confirm disposable imports cannot escape selected roots, malformed requests fail without side effects, logs and exports omit secrets, failed writes preserve prior results, worker failure cannot publish partial data, edited code loses approval, and AI cannot request extra data or actions beyond the current authority. Use synthetic fixtures for these tests. Block restricted code execution when the target isolation controls are unavailable.

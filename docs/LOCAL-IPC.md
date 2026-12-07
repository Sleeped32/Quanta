# Local IPC and artifact transfer

Quanta will use framed subprocess streams for the desktop-owned Python coordinator. The P0-07 comparison ran the same contract over those streams and a private Unix-domain stream socket. Both passed. Streams fit the current one-host, one-coordinator lifecycle and avoid a socket path, listener and peer admission step. A socket becomes relevant if a later milestone needs independent clients or reconnection. [Benchmarks](validation/BENCHMARKS.md#p0-07--local-ipc-on-arch) · [Decision log](DECISIONS.md)

## Production v1 message contract

The [JSON Schema](../packages/contracts/schemas/ipc-v1.schema.json) defines the production payloads. The [shared fixtures](../packages/contracts/fixtures/ipc-v1.json) exercise the same cases in TypeScript, Rust and Python.

| Kind | Payload |
|---|---|
| `request` | `command.op` is `hello` with one to eight offered `versions`, or `cancel` with a `job` ID. |
| `reply` | `result.op` is `hello` with the selected `version` and supported `capabilities`, or `cancel` with the target `job` and its observed `state`. |
| `error` | A stable `code` and a nonempty human-readable `message`. |
| `event` | `event.type` is `progress`, with `job`, `sequence` and `state`. |

Every envelope uses version 1 and a positive unsigned 32-bit correlation ID. Job IDs and sequence numbers use the same numeric bounds. Validators reject unknown fields and tags at each level. Whole JSON numbers round-trip as integers. Parse and validate each message at the boundary. The production receiver enforces handshake state, correlates IDs, and controls frame size and deadlines. The production app records job state in the native catalog. The shared progress envelope remains available for later coordinator-driven jobs.

TypeScript imports `@quanta/contracts/ipc`. Rust uses `quanta_desktop_host::ipc::Message` with Serde. Python uses `quanta_research.ipc.parse_message`.

## Production pipes

The desktop and its owned coordinator exchange a four-byte unsigned big-endian length and 1–65,536 bytes of UTF-8 JSON per frame. After its interpreter check the child emits one readiness marker. The Rust supervisor then negotiates v1 and the required capability over the framed connection. Diagnostics reports Ready only after negotiation.

The Rust host uses one in-flight request and one one-second deadline covering both transmit and receive. Request IDs increase within the connection. The host checks the version, ID and expected reply operation. Both sides reject malformed payloads and invalid lengths. Python also rejects ambiguous duplicate fields and replayed IDs. Transport failure ends the current session. Restart Python reconnects with a fresh negotiation. [Verification](validation/PHASE-1.md#p1-12--typed-local-communication)

## Quanta Lab wire contract

| Element | Prototype contract |
|---|---|
| Frame | A four-byte unsigned big-endian body length followed by 1–65,536 bytes of UTF-8 JSON. Stream reads may split a frame. |
| Envelope | Every message carries `kind`, protocol `version` and a positive request `id`. Requests carry a typed `command` with an `op`. Replies carry a typed `result`, errors carry a stable `code` and message, and events carry a typed `event`. |
| Negotiation | The host offers versions in `hello`. The fixture selects v1 and reports its supported capabilities. Later messages require the valid version and a matching request ID. The host has one request in flight. IDs increase within the session. |
| Progress and cancellation | The synthetic job emits monotonically increasing progress for its job ID. Two successive cancels return the same terminal state. A completed job stays complete. A test command steps the job deterministically. |
| Streaming | One request produces ordered page events and a terminal reply. The fixture caps the page count at 16 and each page carries three integers. The next operation uses a new ID. |
| Failures | A supported envelope with an unsupported operation or bad payload receives a correlated error. Invalid lengths, JSON, envelope shapes or truncated frames close the session. Clean EOF at a frame boundary ends it. |
| Timing | The Rust host bounds connect and individual requests to two seconds and clips request deadlines to a six-second session budget. Read and write deadlines apply to the whole frame, including when bytes arrive gradually. |

Socket mode creates the listener and file under a private per-run directory. The host compares Linux `SO_PEERCRED` with the PID and UID of the Python child before accepting it. Pipe mode reserves stdout for framed replies and events. Both transports close their handles and reap their owned child at session end. [Linux unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html) · [Linux poll(2)](https://man7.org/linux/man-pages/man2/poll.2.html)

## Artifact references

The fixture stages an 8 MiB synthetic file in its private directory and renames it before returning a descriptor with an opaque ID, byte count and SHA-256. Rust resolves the known ID to a fixed filename in that directory. It refuses symlinks and hard links, requires a regular file of the declared size, and verifies the length and digest with a bounded read. Only the descriptor crosses IPC. Drop removes the fixture and socket directory. This tests reference integrity and transport limits. Durable publication, catalog transactions, data formats and recovery belong to P0-09.

## Reproduce

Start Quanta Lab with the [pinned Python environment](PYTHON-RUNTIME.md#development), open **Diagnostics → Local Python IPC**, then choose **Compare transports**. The comparison uses short-lived Python sessions alongside the existing lifecycle probe. P0-08 uses the same frame codec over owned pipes for the [worker coordinator](WORKER-LIFECYCLE.md).

From the repository root, run the same cross-language contract and failure checks directly after provisioning the environment.

```sh
QUANTA_LAB_TEST_PYTHON="$PWD/prototypes/quanta-lab/python/.venv/bin/python" \
  cargo +stable test --manifest-path prototypes/quanta-lab/src-tauri/Cargo.toml \
  --locked --offline native_python_contract_and_transport_measurements -- --ignored --nocapture
```

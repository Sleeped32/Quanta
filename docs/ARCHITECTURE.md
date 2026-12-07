# Quanta architecture

## Baseline to validate

| Concern | Candidate |
|---|---|
| Desktop and operating system | Tauri with Rust host, Arch Linux, Wayland and Sway |
| Desktop application view | React and TypeScript with Nord Research tokens and local appearance preferences. [Settings](UI-UX.md#appearance-settings) |
| Docking and editors | Dockview panels in the production desktop. React Flow, Monaco and native detached windows were exercised in Quanta Lab. [Docking and restore](UI-UX.md#dockable-panels) |
| Charts | Lightweight Charts for financial time series, ECharts for analytical views |
| Research runtime | Managed Python with uv for development, isolated process workers, vectorised numerical routines and Optuna in the later optimisation phase |
| Storage | SQLite for durable metadata, Parquet for market series and large immutable artifacts, DuckDB for analytical reads. [P0-09 evidence](validation/RESULTS.md#p0-09--storage-and-reproducibility) |
| Communication | Tauri frontend-to-host IPC and framed subprocess streams for host-to-core. [Production v1 payload contract](LOCAL-IPC.md#production-v1-message-contract) · [P0-07 comparison](LOCAL-IPC.md#quanta-lab-wire-contract) |
| AI | Direct OpenCode Go API via a private backend adapter |
| Tooling | Cargo, Node and pnpm, Python and uv with separate production and Quanta Lab lockfiles. [Production setup](../README.md#production-dependency-setup) |

These are candidates until confirmed in [Phase 0](validation/PLAN.md). Choose a fallback using measured evidence and record the result in [decisions](DECISIONS.md).

```mermaid
flowchart LR
    UI["React workspaces and inspectors"] <--> HOST["Tauri Rust host"]
    HOST <-->|"Versioned local IPC"| CORE["Python research coordinator"]
    CORE --> WORKER["Isolated worker processes"]
    HOST --> DB["SQLite application catalog"]
    WORKER --> STAGE["Staged Parquet artifacts"]
    CORE --> STAGE
    STAGE --> STORE["Published Parquet artifacts"]
    CORE --> QUERY["DuckDB analytical reads"]
    QUERY --> STORE
    CORE --> PUBLIC["Public market data adapters"]
    HOST --> AI["Private OpenCode Go adapter"]
```

## Ownership

- **React** renders panels, submits typed commands and follows events. Its charts and editors reuse source projections and component metadata. Selected-object state is shared across panels by stable IDs. UI state is versioned and recoverable.
- **Rust host** owns desktop APIs, window lifecycle, file grants, managed child process startup and shutdown the private SQLite application catalog and the network and credential boundary for AI. The Phase 0 spike decides where the provider adapter is implemented inside that boundary.
- **Python coordinator** owns research commands, schema validation, dataset versions, simulation configuration and research artifact publication. The native application catalog holds scheduler metadata and conversation history. The Python coordinator owns research data and artifact provenance. Workers use immutable input handles and a per-run staging directory. A coordinator crash and a worker crash are distinct recovery cases.
- **Workers** run simulations, feature generation and optimisation out of the UI thread. P0-08 established bounded scheduling and recovery with a [synthetic lifecycle probe](WORKER-LIFECYCLE.md). Each job receives a versioned manifest, resource budget and cancellation token. Worker messages carry bounded progress and artifact references. Any isolated custom-code path additionally follows [security](SECURITY.md).
- **Adapters** translate provider payloads at the boundary. Domain logic receives normalised data and explicit capabilities.

## Contracts to settle in Phase 0

Use a versioned envelope for request, reply, error, event and cancellation messages. Include request ID, protocol version, operation and typed payload. Replies carry result or a stable error code with a user-readable message. Progress includes job ID and monotonic sequence. Define a size cap, timeouts and malformed-frame handling before selecting the transport. The handshake negotiates version and capabilities. Stdout is reserved for the protocol if subprocess streams are selected.

Keep window queries and progress messages small. Price series and large traces flow through bounded ranges, paginated summaries or validated file references. Resolve opaque artifact IDs under app-managed roots. Define shutdown and recovery behavior for interrupted requests. Test queue states `queued`, `running`, `succeeded`, `failed`, `cancelled` and `interrupted`, with idempotent cancellation and a single final state.

Publish completed artifacts by staging in app-controlled storage, validating and hashing them, then atomically renaming within the same filesystem before committing their catalog references in SQLite. Entries become complete only once all referenced artifacts are available. On startup, reconcile interrupted jobs, leftover staging files and orphaned final files. Protect inputs referenced by retained experiments. Migration and backup checks include catalog references, content checksums and import schema versions.

The P0-09 probe validates this publication order with a single SQLite writer, transactional migrations, content-addressed Parquet artifacts and snapshot reads. It reopens the catalog after forced writer termination and recomputes a stored summary from the persisted input and cutoff. See D-26 in the [decision log](DECISIONS.md).

## Working layout

| Path | Ownership |
|---|---|
| `prototypes/quanta-lab/` | Independent Quanta Lab workspace and Phase 0 validation baseline |
| `tests/reference/` | Independent accounting and chronological fixtures |
| `apps/desktop/` | Production React shell and Tauri host under `src-tauri/`. The host's `desktop` feature embeds the built frontend. |
| `packages/contracts/` | Production workspace member for shared schemas and examples |
| `research/` | Python project and `src/quanta_research/` package for the coordinator, workers and research domain |
| `docs/validation/` | Validation plans and evidence |

P1-01 establishes these paths without external runtime dependencies. P1-02 defines the supported toolchain versions and commits each production lockfile. P1-03 introduces shared contracts, and P1-06 builds the first desktop shell. Review each prototype component against its evidence before promotion. [Decisions D-32 and D-33](DECISIONS.md)

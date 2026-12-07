# Phase 1 validation

## P1-01 — Production monorepo

**7 December 2026 · baseline `b78e3cb`.** Tested a clean export of the staged scaffold on Arch Linux x86-64 with Node 26.13.1, pnpm 11.25.0, Cargo 1.100.0, CPython 3.14.10 and uv 0.13.7. The export started without installed dependencies or build outputs. Offline installs used the machine's existing dependency caches.

### Production scaffold

| Check | Result |
|---|---|
| `pnpm list --recursive --depth -1 --json` | Before the scaffold, the assertion found only `quanta-lab`. With the scaffold, it found the private root, `@quanta/desktop` and `@quanta/contracts` at their expected paths. |
| Cargo format and offline check against `apps/desktop/src-tauri/Cargo.toml` | Passed. Cargo compiled the dependency-free `quanta-desktop-host` library. |
| Offline `uv sync --project research` and Python import using `PYTHONPATH=research/src` | Passed. Python imported the package from the production source tree. uv used the installed CPython 3.14.10 and reported its inferred Python floor because the production floor belongs to P1-02. |

### Quanta Lab regression

In a disposable fixture, the Lab command resolved the production workspace when the nested marker was absent. Adding the marker made it resolve only `quanta-lab`. The clean export's frozen offline pnpm install populated the prototype's own `node_modules` and created no root lockfile. The locked offline uv sync provisioned the Lab with its storage dependency group. All three Lab lockfiles matched the baseline byte for byte after setup.

| Check | Result |
|---|---|
| [Handoff frontend build](../../HANDOFF.md#build-and-test) and graph tests | TypeScript/Vite built successfully, and 4 tests passed. Vite reported the existing large-chunk and dependency directive warnings. |
| Locked offline Rust test and build with `cargo +stable` | Format check and Tauri build passed. All 36 tests passed with `--include-ignored` and `QUANTA_LAB_TEST_PYTHON` set to the clean Lab environment, including IPC and worker integration. |
| [Reference tests and parity](../STRATEGY-FRAMEWORK.md#p0-12-strategy-contract-and-batch-boundary) | 19 tests passed. Exact parity passed on the 10,000- and 100,000-candle synthetic datasets. |
| `verify_market.py` and `verify_storage.py` with the locked Lab Python environment | 4 market-adapter tests and 5 storage tests passed. Storage replay reproduced the 10,000- and 1,000,000-candle fixtures. |

These are headless checks. The [Phase 0 results](RESULTS.md) hold the original Arch/Sway desktop and live provider evidence. The production scaffold contains workspace metadata and source entry points. P1-02 owns committed production lockfiles, P1-03 owns shared contract schemas, and P1-06 owns the application shell.

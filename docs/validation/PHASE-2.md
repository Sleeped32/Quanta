# Phase 2 validation

Market Explorer delivers the v0.2 Market workstation. Record commands, inputs, results and observed limits here by [task ID](../../TASKS.md#phase-2--market-explorer).

## Foundation baseline

**7 December 2026 · baseline `fb8a2fc`.** The primary checkout on local `master` and the linked Phase 0 worktree were clean. GitHub `refs/heads/main` matched `fb8a2fc0fe8d2450b6e5e5b3e8d22cca8a24fd93` before the kickoff edits.

| Command | Observed result |
|---|---|
| `./scripts/check-foundation.sh --native` | Exited 0. Frozen offline installs, type checks, frontend build, Rust formatting and strict Clippy passed. All 63 automated cases passed (27 TypeScript contract, 15 desktop, 3 Python and 18 Rust). The opt-in public model discovery test was ignored. Vite still warned about the 666.14 kB JavaScript chunk. |
| Native stage of the same gate | The locked native build passed. Two desktop processes used a disposable headless Sway profile and loopback provider. Review and Results restored, the Python job returned 85,344, three GLM-5.3 loopback turns completed with one routing ID, and SQLite integrity was `ok`. |
| `cargo +stable clippy --manifest-path apps/desktop/src-tauri/Cargo.toml --locked --offline --features desktop --all-targets -- -D warnings` | Exited 0. |

The run covered the current production checkout. The prior [clean-export check](PHASE-1.md#p1-20--integration-and-regression-checks) and [authenticated Go check](PHASE-1.md#authenticated-trading-mentor-check) remain separate Phase 1 evidence. Quanta Lab's [public market-data and network-isolated reopen checks](RESULTS.md#p0-10--historical-data-acquisition) are the Phase 0 reference for later production verification.

## P2-01 — Instrument and market data contract

**Passed on 7 December 2026 · baseline `2ae863b`.** The fresh isolated checkout passed the Foundation gate before edits. The new TypeScript, Rust and Python tests initially failed because their market-data modules were absent. An intermediate run also caught that the unknown-field fixture had lost its extra property. Restoring the property made all validators reject that case.

| Check | Observed result |
|---|---|
| Draft 2020-12 using jsonschema 4.26.0 | The schema passed its meta-schema check. Across 48 synthetic fixtures, 17 passed structural validation and 31 were rejected. The nine additional runtime rejections exercise timing, OHLC, asset and instrument relationships. |
| TypeScript 5.9.3 on Node 26.13.1 | `pnpm --filter @quanta/contracts run typecheck` and `pnpm --filter @quanta/contracts test` passed. The market-data package export accepted and round-tripped 8 fixtures and rejected 40. |
| Rust 1.100.0 | The locked offline `market_data` integration test passed. It accepted and round-tripped 8 fixtures and rejected 40. |
| CPython 3.14.10 | The `test_market_data.py` fixture test passed. It accepted and round-tripped 8 fixtures and rejected 40. |
| `./scripts/check-foundation.sh --native` | Exited 0. Frozen installs, frontend build, Rust formatting, strict Clippy and all 113 offline tests passed (75 contract, 15 desktop, 4 Python and 19 Rust). The native Sway smoke run passed workspace restore, the Python job and loopback mentor continuity. The existing 666.14 kB Vite chunk warning remained. |

The fixture suite covers exact values beyond the JavaScript safe integer range, canonical integer millisecond round trips, delayed and incomplete candles, malformed prices, and venue or instrument mismatches. P2-01 verifies individual records and their instrument context. Provider acquisition, dataset sequence quality and snapshot publication are later Phase 2 tasks. [Contract](../RESEARCH-ENGINE.md#production-v1-market-data-contract) · [Shared fixtures](../../packages/contracts/fixtures/market-data-v1.json)

Run the [focused runtime checks](../superpowers/plans/2026-12-07-market-data-contract.md#build-and-verify-p2-01) from the repository root. For the independent structural check, use a disposable Python environment with jsonschema 4.26.0 installed. The development host provides it through system site packages.

```sh
p2_schema_env=$(mktemp -d -t quanta-market-schema.XXXXXXXX)
python -m venv --system-site-packages "$p2_schema_env"
"$p2_schema_env/bin/python" -I - <<'PY'
import json
from pathlib import Path

from jsonschema import Draft202012Validator

contracts = Path("packages/contracts")
schema = json.loads((contracts / "schemas/market-data-v1.schema.json").read_text())
fixtures = json.loads((contracts / "fixtures/market-data-v1.json").read_text())
Draft202012Validator.check_schema(schema)
validator = Draft202012Validator(schema)
for case in fixtures:
    assert validator.is_valid(case["record"]) == case["structuralValid"], case["name"]
    for field in ("instrument", "canonical"):
        if field in case:
            validator.validate(case[field])
print(f"Structural validation matched all {len(fixtures)} fixture expectations.")
PY
```

## P2-02 — Historical data provider interface

**7 December 2026 · baseline `ba71220`.** The focused test initially failed because the provider module was absent. All seven tests subsequently passed with the in-memory adapter and P2-01 instrument and candle fixtures. They exercised valid and empty reads, detached results, capability limits, rejection before adapter I/O, invalid or missing metadata, malformed and misattributed candles, completeness, availability cutoff, range and stream limits. Live exchange verification belongs to P2-03.

The Foundation gate (`./scripts/check-foundation.sh --native`) passed 120 offline tests, strict Clippy and the native Sway workspace, job and loopback mentor checks. The existing 666.14 kB Vite chunk warning persisted.

Run `PYTHONPATH=research/src research/.venv/bin/python -B -m unittest discover -s research/tests -p test_market_provider.py` from the repository root. [Conformance tests](../../research/tests/test_market_provider.py)

## P2-03 — Binance public spot adapter

**7 December 2026 · baseline `a91fbee`.** A live unauthenticated read returned 1,000 consecutive one-minute BTC/USDT candles for 1 January 2024, 00:00 through 16:39 UTC. Binance reported a current tick size of 0.01 USDT and quantity step of 0.00001 BTC. Historical trading rules and actual publication latency remain unverified.

Run with `PYTHONPATH=research/src research/.venv/bin/python -B` from the repository root:

```python
from quanta_research.binance_spot import BinanceSpotProvider
from quanta_research.market_provider import HistoryRequest, read_history

result = read_history(BinanceSpotProvider(), HistoryRequest(
    "binance", "BTCUSDT", 60_000, 1704067200000, 1704127200000, 1704127200000,
))
```

The raw REST kline body had SHA-256 `fef27bc948fcd29b63abb8b71bba63fee150b700d74dc22dc9bb0cae93d25fa7`. The separately downloaded [Binance daily ZIP](https://data.binance.vision/data/spot/daily/klines/BTCUSDT/1m/BTCUSDT-1m-2024-01-01.zip) contained 1,440 CSV rows and had SHA-256 `4ec2915e610ab4e9a4d5e86a5ada1c15bbf6b5db343cdb385681d6ac97166a4e`. All 1,000 returned opens matched the expected minute grid and archive timestamp. All exclusive closes matched archive close plus one millisecond and all five OHLCV fields matched using exact decimal comparison. The first and last closing prices were 42,298.61 and 42,778.10 USDT.

The adapter clips reads to fully enclosed minutes using the request cutoff and Binance server clock. It models availability at exclusive close. Offline adapter cases cover an unaligned start, an active minute, decimal normalization and a malformed close timestamp. The current scope is BTCUSDT, one-minute candles and one page per request. P2-06 owns retries and rate limits.
The Foundation gate (`./scripts/check-foundation.sh --native`) exited 0. All 123 offline tests passed, including the shared contract fixtures and three new adapter tests. Strict Clippy, the locked build and native Sway checks for workspace restore, Python job results and mentor continuity passed. The existing Vite chunk-size warning persisted.

## P2-06 — Binance rate limits and retries

**7 December 2026 · baseline `8d55a3d`.** Each public Binance GET has three total attempts. Retryable failures include timeouts, connection errors, temporary DNS failures, incomplete bodies and HTTP 408, 429, 500, 502, 503 or 504. Backoff starts at one second and doubles for the second retry. A valid Binance Retry-After in seconds can extend either wait up to 30 seconds. Longer waits end the call immediately. The process retains the cooldown deadline for 429 and 418, including after exhaustion. HTTP 418 ends the call immediately. A ban without a duration sets a two-minute fallback cooldown. Cooldowns expire on a monotonic clock and are local to one process.

Run `PYTHONPATH=research/src research/.venv/bin/python -B -m unittest discover -s research/tests -p test_binance_retry.py`. The four tests inject HTTP responses and advance a virtual clock at the transport boundary.

| Scenario | Observed result |
|---|---|
| HTTP 429 with Retry-After 4, then a short body, then success | The adapter waited four and two seconds, issued the identical kline request three times, closed the partial stream and returned the complete body. |
| Timeout, HTTP 502, HTTP 503 | Exactly three attempts and two sleeps. The caller received the original final 503. |
| HTTP 429 with Retry-After 120 | The first call stopped immediately. A request to another endpoint during the cooldown made zero network calls. After expiry the next request succeeded. |
| HTTP 400, 403, 418 | Each response ended its request after one attempt with zero sleeps. |

A separate live `read_history` for BTCUSDT at 00:00 UTC on 1 January 2024 returned the P2-03 reference close of 42,298.61 USDT and volume of 35.92724 BTC. Failure and rate-limit evidence comes from the deterministic fixtures. The live check covered normal acquisition.
The Foundation gate (`./scripts/check-foundation.sh --native`) exited 0 with 127 offline tests passing and the opt-in model discovery test ignored. Strict Clippy, the locked build and native Sway checks for workspace restore, Python job results and mentor continuity passed.

## P2-07 — Sequence quality validation

The mixed six-row fixture produced four distinct valid opens, a duplicate at row 3, late arrivals at rows 2 and 3, an incomplete candle at row 4, and an invalid venue at row 5. The exact gap was [120000, 240000) ms. Empty and contiguous fixtures had zero findings. Run the Python unittest discovery for test_market_quality.py. The Foundation gate with --native passed all 129 offline tests and the Sway smoke checks.

## P2-08 — Timestamp and candle normalisation

Three focused Python unittest cases in test_market_normalize.py passed. Second, millisecond, microsecond and nanosecond encodings of an inclusive close all produced the same exclusive close and delayed availability. Unsorted input, identical duplicates, incomplete rows and gaps retained their quality evidence. Conflicting duplicates, a wrong venue and fractional milliseconds raised errors. The Foundation gate with --native passed 132 offline tests and native Sway checks.

## P2-09 — Timeframe resampling

Three focused cases in test_market_resample.py verified exact OHLCV including a 33-digit volume, shuffled-input determinism, delayed availability, partial edges, an internal gap and an incomplete source minute. In the sparse two-minute fixture only the bucket opening at 360000 ms qualified. Off-grid data, mixed providers and fractional ratios failed. The Foundation gate with --native passed 135 offline tests and native Sway checks.

## P2-10 — Parquet candle storage

Two focused cases in test_market_parquet.py covered 4,100 rows across two row groups, an empty series, exact volume 9007199254740993.00000001, attempted overwrite and failed-write cleanup. The locked offline setup installed PyArrow 26.0.1. The Foundation gate with --native passed 137 offline tests and native Sway checks.

## P2-11 — Dataset fingerprints and versioning

Two concurrent publications returned the same ID. A child version reopened with two candles while the parent retained one candle and its duplicate finding. Cancellation before catalog insertion, missing-parent rejection and detection of corrupted artifact bytes passed. Run test_market_catalog.py with Python unittest discovery. The Foundation gate with --native passed 139 offline tests and native Sway checks. Forced power loss was outside this run. Cancellation after linking can leave an unreferenced content-addressed artifact.

## P2-04 — Paginated historical downloads

Two live Binance pages covered all 1,440 minutes on 1 January 2024. Every reopened UTC interval and exact OHLCV matched the separately downloaded Binance daily archive identified in P2-03. Version cabf5731ba8615aba10d725991cd55f700fc869b19a03b2b7085edb91154ba32 had zero gaps or row findings. Offline tests covered an unaligned start, an empty middle page, clipping to the cutoff, cancellation and a later page failure with zero catalog entries. The Foundation gate with --native passed 141 offline tests and native Sway checks.

## P2-05 — Incremental dataset updates

Live Binance verification extended a 1,000-minute parent (d57d7effa350bb45da0886a7d5d05e678f7cdfab2115bc80b2abf0e016ff8774) to the full 1,440-minute UTC day (7815e193c02fb16ac27d463d68a57ecfe952be5ca4d185e77e99726fcb96cfef). Both reopened locally, all 1,000 prefix records matched and the child had zero quality findings. Offline fixtures verified the delta start, inter-version gap, identical replay ID, empty-update reuse and parent survival after failure and cancellation. The Foundation gate with --native passed 143 offline tests and native Sway checks. All 34 Python tests also passed after tightening timestamp validation and closing a test database connection.

## P2-12 — Local market imports

Two representative local files imported shuffled, duplicated second-unit candles with exact volume 0.00001. After deleting both input files the published versions reopened with sorted opens, duplicate and ordering findings, and source hashes. Duplicate CSV columns, invalid OHLC and floating-point Parquet columns failed before publication. The Foundation gate with --native passed 145 offline tests and native Sway checks.

## P2-13 — Desktop dataset library

In a disposable headless Sway desktop, opening Market Explorer showed the seeded two-candle BTCUSDT version. Selecting it with a Wayland virtual pointer displayed the instrument, venue, source, count, verified status and full ID b12565df84801b1fea33c683431cb27c190f93c67eba45474a7fd53cd38263fa. The Foundation gate with --native passed. A focused Rust test also verified missing catalog, page offset, valid open, corrupt bytes and invalid ID rejection. An initial Rust build exposed SQLite integer and digest formatting type errors; the corrected build passed.

## P2-14 — Desktop download manager

A live native Sway click downloaded 1 January 2024 from an empty disposable profile. The UI reported publication and listed 1,440 candles; SQLite returned the same cabf5731ba8615aba10d725991cd55f700fc869b19a03b2b7085edb91154ba32 version as P2-04. The Foundation gate with --native passed. An additional deterministic worker test verified inclusive UTC dates and cancellation before extending a published parent. Cancellation is cooperative between pages and publication checkpoints.

## P2-15 — Historical price chart

After interruption the staged work was recovered from the primary checkout. The native Foundation gate passed, and the Sway webview displayed 240 of 1,440 real BTCUSDT candles with a final closing price of 44179.55. The Python page test checked a row-group boundary, partial tail, empty tail and invalid offset.

## P2-16 — Chart navigation and crosshairs

A native Sway pointer selected Older from the latest 240 candles of 1 January 2024. Rows 961–1200 appeared. At 18:07 UTC all five displayed OHLCV values matched archive row 1088, including close 42998.99 and volume 114.62529. Offline Foundation checks and the locked binary build passed. The combined command was interrupted after build; rerunning its native Sway stage separately passed.

## P2-18 — Basic indicator calculations

All 40 Python tests passed. Independent three-close windows [2,4,9] and [4,9,8] returned means 5 and 7, minima 2 and 4 and maxima 9. The first result retained delayed availability at 6000 ms. A gap restarted warm-up. Duplicate opens and invalid periods failed.

## P2-17 — Volume and indicator overlays

All 240 SMA20 and volume values in the final page matched an independent computation from the Binance daily CSV. The first mean was 43469.2755. A native Sway walkthrough also rendered the overlay and volume after paging to rows 961–1200. The Foundation gate with --native passed.

## P2-19 — Indicator playground

The native Sway playground displayed the calculation and period controls, warm-up policy and SMA20 overlay. Across seven periods, independent archive calculations matched all 5,040 values for three metrics over 240 displayed bars. The Foundation gate with --native passed.

## P2-20 — Dataset quality inspector

Native Sway displayed five source rows, four distinct opens, four row findings and one gap for the mixed fixture. The duplicate, two late arrivals and incomplete candle matched their source indexes. The displayed gap ran from 00:02 to 00:04 UTC on 1 January 1970. The Foundation gate with --native passed.

## P2-21 — Saved chart settings

Native Sway restored the saved volume-off setting and enabled price overlay after closing Quanta, restarting, and reopening the 1,440-row BTCUSDT snapshot. A separate Node test verified template serialization and rejection of malformed, unsupported and invalid-period records. Offline Foundation tests and the locked native build passed. The combined command ended during native smoke; the standalone native regression passed.

## Phase 2 exit gate

**Gate met on 7 December 2026 at checkpoint `c769076`.**

| Criterion | Observed result |
|---|---|
| Public acquisition and import | The desktop download and two-page API read independently published the same 1,440-candle ID. Every UTC timestamp and OHLCV value matched the separate daily archive. CSV and Parquet imports through the production research API reopened after both originals were deleted. [Downloads](#p2-04--paginated-historical-downloads) · [Imports](#p2-12--local-market-imports) |
| Immutable history and quality | A live 1,000-candle parent and 1,440-candle child retained their separate IDs and exact common prefix. Offline fixtures covered cancellation, corruption, malformed rows and failed updates. The native inspector reproduced the source duplicate, out-of-order, incomplete and gap findings. [Extensions](#p2-05--incremental-dataset-updates) |
| Interactive exploration | The native chart paged real data and reproduced independently checked crosshair and rolling values. A separate two-launch Sway run with only loopback networking reopened the stored public version and exercised saving chart settings. [Chart settings](#p2-21--saved-chart-settings) |
| Regression | Locked builds, strict Clippy, shared fixtures and the native Foundation stages passed. A final network-isolated run of all 40 Python tests passed, including both import formats, both immutable versions and failure cases. The dedicated chart settings test passed. |

Live coverage is Binance BTCUSDT one-minute history for the sampled date. Import is available through the local Python research API. Source coverage outside observed rows, historical exchange rule changes, real exchange bans and physical power-loss durability remain unverified.

# P2-01 Market Data Contract Implementation Plan

> Implement and review directly in Codex using Superpowers executing-plans. Track the steps below against P2-01.

**Goal**

Define the first production market records consumed by provider adapters, normalisation, and Explorer.

**Architecture**

A separate versioned JSON Schema describes the records. TypeScript and Rust validate records crossing their application boundaries, and Python owns research validation and later publication. The three implementations use one synthetic fixture set, following the production IPC contract pattern.

**Tech stack**

JSON Schema draft 2020-12, TypeScript and Node, Rust and Serde, and CPython.

**Spec**

[Market observations and charting](../../SPECIFICATION.md#market-observations-and-charting), [research data contract](../../RESEARCH-ENGINE.md#data-contract) and [P2-01 acceptance](../../IMPLEMENTATION-BACKLOG.md#p2-01-kickoff). The proposed wire choices are recorded in D-52 in the [decision log](../../DECISIONS.md).

## Constraints and interfaces

- Use historical spot OHLCV. Keep acquisition, retries, import, sequence quality, resampling, charting and snapshot publication in their assigned Phase 2 tasks.
- Both record types have `version: 1` and a `kind` discriminator of `instrument` or `candle`. Reject unsupported versions, types and unknown fields. Opaque IDs and asset codes use 1–128 characters and match `^[A-Za-z0-9][A-Za-z0-9._:-]*$`. Treat all IDs as data when later tasks resolve storage.
- An instrument contains `instrumentId`, `venue`, `marketType: "spot"`, `baseAsset`, `quoteAsset`, `priceTick` and `quantityStep`. Its identity is stable across providers for the same venue and spot pair. Base and quote differ. Tick and step express price increments and base quantity increments.
- A candle contains `instrumentId`, `venue`, `provider`, `sourceSnapshotId`, `timeframeMs`, `openTimeMs`, `closeTimeMs`, `availableTimeMs`, `complete`, `open`, `high`, `low`, `close` and `volume`. `sourceSnapshotId` is an opaque provenance reference. A candle accepted with instrument context must match both its ID and venue.
- Use UTC Unix milliseconds and nonnegative safe JSON integers up to `9007199254740991`. Require a positive timeframe, an exclusive close exactly one timeframe after open, and an availability time at or after close for completed bars. Incomplete bars carry `availableTimeMs: null` and are ineligible for completed history.
- Use canonical base-10 decimal strings of up to 64 ASCII characters for precise amounts. Use plain digits with an optional fractional part, no sign, exponent, whitespace, redundant leading zeros or trailing fractional zeros. Zero is `"0"`. Prices, ticks and steps are positive. Volume is nonnegative and in base units. Compare OHLC values exactly and require `low ≤ min(open, close) ≤ max(open, close) ≤ high`.
- Apply structural constraints in the JSON Schema and enforce cross-field timing, OHLC, and instrument relationships in each runtime validator. Use the existing locked toolchains and retain the production IPC v1 envelope.

## Review focus

| Scenario | Fixture expectation |
|---|---|
| A price or volume exceeds JavaScript's exact integer range | A decimal string such as `"9007199254740993.00000001"` round-trips byte for byte as an amount. A JSON number in that amount field fails. |
| A bar claims to be known before it closes | An open at `1735689600000`, close at `1735689660000`, and availability one millisecond earlier fail. Availability at the close passes. |
| A partial final bar is accidentally treated as complete | An incomplete record with null availability passes. The same record with a numeric availability fails. A complete record with null availability fails. |
| Malformed prices pass lexically valid JSON | A high of `"99.99"` paired with a close of `"100"` fails. Negative volume and zero price also fail. |
| Two venues use the same display assets | A candle with the right base instrument ID and the wrong venue fails contextual validation. A missing or empty source snapshot ID fails structural validation. |

## Build and verify P2-01

- [ ] Create `packages/contracts/fixtures/market-data-v1.json` with a valid metadata record, valid completed and incomplete candles, and the review cases above. Model each case with `name`, `record`, `structuralValid`, `valid`, optional `instrument` and optional `canonical`. Add unsupported version, unknown field, fractional/unsafe timestamp, mismatched timeframe, noncanonical decimal, invalid base/quote and mismatched instrument ID cases. A valid case defaults to a canonical record equal to its input. Assert parsed values and rejections as well as structural outcomes.
- [ ] Add fixture tests in `packages/contracts/tests/market-data.test.mjs`, `apps/desktop/src-tauri/tests/market_data.rs` and `research/tests/test_market_data.py`. Run the commands below and confirm the new tests fail before the contract exists.
- [ ] Add `packages/contracts/schemas/market-data-v1.schema.json` and the types and validators in `packages/contracts/src/market-data.ts`. Export the contract through `packages/contracts/package.json` and include the new module in its typecheck. TypeScript exposes `parseMarketRecord(value: unknown): MarketRecord` and `validateCandleForInstrument(candle: Candle, instrument: Instrument): void`, throwing on invalid input.
- [ ] Add `apps/desktop/src-tauri/src/market_data.rs` and export the module in `apps/desktop/src-tauri/src/lib.rs`. Expose `parse_market_record(value: serde_json::Value) -> Result<MarketRecord, MarketDataError>` and `Candle::validate_for(&self, instrument: &Instrument) -> Result<(), MarketDataError>`. Serialise accepted records in the shared JSON representation.
- [ ] Add `research/src/quanta_research/market_data.py`. Expose `parse_market_record(value: object) -> MarketRecord` and `validate_candle_for_instrument(candle: Candle, instrument: Instrument) -> None`. Return JSON-compatible typed records and raise `ValueError` on invalid input.
- [ ] Validate the schema itself and compare `Draft202012Validator.is_valid(case["record"])` with `structuralValid` for every case using an isolated verification environment with `jsonschema`. Keep this verification tool outside the production locks. Compare the runtime verdict after any required instrument check with `valid`, and compare each accepted output with its canonical record.
- [ ] Rerun the focused checks and the offline Foundation gate. Record the fixture totals, tool versions, commands and results in [Phase 2 validation](../../validation/PHASE-2.md#p2-01--instrument-and-market-data-contract). Update the task state, status, decision log, handoff and changelog. Review the scoped set before committing and publishing the verified checkpoint.

```sh
pnpm --filter @quanta/contracts run typecheck
pnpm --filter @quanta/contracts test
cargo +stable test --manifest-path apps/desktop/src-tauri/Cargo.toml --locked --offline --test market_data
PYTHONPATH=research/src research/.venv/bin/python -B -m unittest discover -s research/tests -p test_market_data.py
./scripts/check-foundation.sh
```

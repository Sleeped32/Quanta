import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { parseMarketRecord, validateCandleForInstrument } from "@quanta/contracts/market-data";

const fixtures = JSON.parse(readFileSync(new URL("../fixtures/market-data-v1.json", import.meta.url), "utf8"));
for (const { name, record, valid, instrument, canonical = record } of fixtures) {
  test(`market data: ${name}`, () => {
    if (instrument) {
      const candle = parseMarketRecord(record);
      const context = parseMarketRecord(instrument);
      assert.equal(candle.kind, "candle");
      assert.equal(context.kind, "instrument");
      if (!valid) {
        assert.throws(() => validateCandleForInstrument(candle, context), TypeError);
        return;
      }
      validateCandleForInstrument(candle, context);
    }
    if (valid) {
      const parsed = parseMarketRecord(record);
      assert.deepEqual(parsed, canonical);
      assert.deepEqual(parseMarketRecord(JSON.parse(JSON.stringify(parsed))), canonical);
    } else {
      assert.throws(() => parseMarketRecord(record), TypeError);
    }
  });
}

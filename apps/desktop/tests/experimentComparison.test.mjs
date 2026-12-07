import assert from "node:assert/strict";
import test from "node:test";
import { comparisonDifferences, normaliseResultId } from "../src/research/experimentComparison.ts";

test("comparison preserves configuration differences and equivalent exact starting cash", () => {
  const first = {
    config: { dataset_id: "a", initial_cash: "99999999999999999999.1", fee_bps: 0, slippage_bps: 0 },
    quoteAsset: "USDT",
    metricRegistryVersion: 13,
  };
  const equivalent = { ...first, config: { ...first.config, initial_cash: "99999999999999999999.100" } };
  assert.deepEqual(comparisonDifferences([first, equivalent]), []);
  const second = {
    ...first, config: { ...first.config, dataset_id: "b", initial_cash: "99999999999999999999.2", fee_bps: 100 },
    quoteAsset: "USD", metricRegistryVersion: 12,
  };
  assert.deepEqual(comparisonDifferences([first, second]),
    ["Dataset", "Quote asset", "Starting cash", "Execution fees", "Metric registry"]);
});

test("result IDs are canonical and invalid identifiers never reach the reader", () => {
  assert.equal(normaliseResultId(`  ${"A".repeat(64)}\n`), "a".repeat(64));
  assert.equal(normaliseResultId("../result"), undefined);
  assert.equal(normaliseResultId("a".repeat(63)), undefined);
});

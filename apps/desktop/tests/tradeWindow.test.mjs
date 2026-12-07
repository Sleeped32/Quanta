import assert from "node:assert/strict";
import test from "node:test";
import { tradeWindowOffset, tradeRowHeight, tradeWindowSize } from "../src/research/tradeWindow.ts";

test("trade windows cover the viewport at overlapping boundaries and near the last row", () => {
  const total = 125000;
  for (const first of [0, 1, 11, 12, 13, 24, 125, 2463, 124994]) {
    const start = tradeWindowOffset(first * tradeRowHeight + 2, total);
    assert.ok(start <= first);
    assert.ok(start + tradeWindowSize >= Math.min(first + 8, total));
  }
  assert.equal(tradeWindowOffset(0, 0), 0);
  assert.equal(tradeWindowOffset(-20, total), 0);
  assert.ok(tradeWindowOffset(total * tradeRowHeight * 2, total) < total);
});

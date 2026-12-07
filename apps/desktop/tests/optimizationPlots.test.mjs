import assert from "node:assert/strict";
import test from "node:test";
import { axisRange, heatmapFor } from "../src/research/optimizationPlots.ts";

test("an all-equal axis expands without obscuring a zero drawdown", () => {
  const [low, high] = axisRange([0, 0], 0);
  assert.equal(low, 0);
  assert.ok(high > low);
  assert.deepEqual(axisRange([-0.1, 0.3]), [-0.1, 0.3]);
});

test("the heatmap holds non-axis controls fixed and leaves unsampled cells empty", () => {
  const points = [
    { parameters: { period: 1, fee_bps: 0, stop_bps: 100 }, netReturn: "0.1", resultId: "a", trial: 1 },
    { parameters: { period: 2, fee_bps: 10, stop_bps: 100 }, netReturn: "-0.2", resultId: "b", trial: 2 },
    { parameters: { period: 1, fee_bps: 10, stop_bps: 200 }, netReturn: "0.3", resultId: "c", trial: 3 },
  ];
  const grid = heatmapFor(points, "period", "fee_bps", { stop_bps: 100 });
  assert.deepEqual(grid.columns, [1, 2]);
  assert.deepEqual(grid.rows.map(row => row.level), [10, 0]);
  assert.deepEqual(grid.rows.map(row => row.cells.map(cell => cell?.resultId ?? null)), [[null, "b"], ["a", null]]);
});

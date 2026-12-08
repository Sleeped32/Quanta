import assert from "node:assert/strict";
import test from "node:test";
import { signalTrace } from "../src/research/signalTrace.ts";

test("signal traces keep false values and known inputs through output warm-up", () => {
  const rows = [
    { open_ms: 0, state: "unavailable", value: null, inputs: {input: "5"} },
    { open_ms: 60000, state: "value", value: false, inputs: {input: "8"} },
    { open_ms: 180000, state: "value", value: true, inputs: {input: "9"} },
    { open_ms: 120000, state: "late", value: null, inputs: {input: null} },
    { open_ms: 240000, state: "value", value: false, inputs: {input: "0"} },
  ];
  assert.deepEqual(signalTrace(rows), {
    points: [null, 0, 1, null, 0],
    connects: [false, false, false, false, false],
    boolean: true,
  });
  assert.deepEqual(signalTrace(rows, "input"), {
    points: [5, 8, 9, null, 0],
    connects: [false, true, false, false, false],
    boolean: false,
  });
});

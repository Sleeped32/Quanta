import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { buildWizardDraft } from "../src/research/strategyWizard.ts";

const example = JSON.parse(readFileSync(new URL("../../../tests/reference/spot-strategy-v1.json", import.meta.url)));
const values = { strategyId: "new-research", fast: "4", slow: "12", quantity: "125000", lookback: "6" };

test("structured wizard edits a detached one-minute strategy draft", () => {
  const { kind, draft } = buildWizardDraft("structured", values, example);
  assert.equal(kind, "structured");
  assert.equal(draft.definition.id, "new-research");
  assert.equal(draft.definition.allocation.quantity_atoms, 125000);
  assert.equal(draft.definition.nodes.find(node => node.id === "short").period, 4);
  assert.equal(draft.definition.nodes.find(node => node.id === "long").period, 12);
  assert.equal(example.nodes.find(node => node.id === "short").period, 3);
  assert.equal(draft.parent_id, undefined);
});

test("programmatic wizard creates a scoped starter manifest and source", () => {
  const { kind, draft } = buildWizardDraft("programmatic", values, example);
  assert.equal(kind, "programmatic");
  assert.deepEqual(JSON.parse(draft.manifest), {
    schema: 1, id: "new-research", timeframe: "1m", lookback_bars: 6, parameters: {},
  });
  assert.match(draft.source, /^def on_close\(context\):/);
  assert.equal(draft.parent_id, undefined);
});

test("wizard rejects incomplete or out-of-range settings", () => {
  for (const changes of [{ strategyId: "with spaces" }, { fast: "0" }, { fast: "12" }, { slow: "513" },
    { quantity: "1e5" }, { quantity: "9007199254740992" }]) {
    assert.throws(() => buildWizardDraft("structured", { ...values, ...changes }, example));
  }
  assert.throws(() => buildWizardDraft("programmatic", { ...values, lookback: "513" }, example));
});

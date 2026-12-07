import assert from "node:assert/strict";
import test from "node:test";
import { activeInspection, setInspection } from "../src/workspace/inspectorSelection.ts";

const dataset = { kind: "Dataset", id: "market", title: "BTCUSDT", fields: [] };
const component = { kind: "Strategy component", id: "short", title: "Exponential moving average", fields: [] };

test("the inspector follows only the active open document", () => {
  const state = { workspace: "research", workspaces: { research: {
    active: "market-explorer", open: ["market-explorer", "strategy-studio"],
  } } };
  const selections = setInspection(setInspection({}, "market-explorer", dataset), "strategy-studio", component);
  assert.equal(activeInspection(state, selections), dataset);
  state.workspaces.research.active = "strategy-studio";
  assert.equal(activeInspection(state, selections), component);
  state.workspaces.research.open = ["market-explorer"];
  assert.equal(activeInspection(state, selections), undefined);
});

test("clearing one document selection preserves the other selections", () => {
  const state = setInspection({ "market-explorer": dataset }, "strategy-studio", component);
  assert.equal(setInspection(state, "strategy-studio", component), state);
  const cleared = setInspection(state, "strategy-studio", undefined);
  assert.equal(cleared["strategy-studio"], undefined);
  assert.equal(cleared["market-explorer"], dataset);
});

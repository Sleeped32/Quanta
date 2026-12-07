import assert from "node:assert/strict";
import test from "node:test";
import {
  documents, initialNavigation, navigate, panels, parseNavigation, workspaces,
} from "../src/workspace/navigation.ts";

test("workspace, document and panel IDs are stable and unique", () => {
  assert.deepEqual(Object.keys(workspaces), ["research", "review"]);
  assert.deepEqual(Object.keys(documents), ["market-explorer", "strategy-studio", "results", "historical-replay", "research-command-centre"]);
  assert.deepEqual(Object.values(panels), ["workspace-explorer", "workspace-document", "workspace-inspector"]);
});

test("opening a document twice selects one tab and preserves each workspace's selection", () => {
  let state = initialNavigation();
  state = navigate(state, { type: "open", id: "strategy-studio" });
  state = navigate(state, { type: "open", id: "strategy-studio" });
  assert.deepEqual(state.workspaces.research, {
    open: ["market-explorer", "strategy-studio"], active: "strategy-studio",
  });
  state = navigate(state, { type: "switch", workspace: "review" });
  assert.equal(navigate(state, { type: "open", id: "market-explorer" }), state);
  state = navigate(state, { type: "switch", workspace: "research" });
  assert.equal(state.workspaces.research.active, "strategy-studio");
  assert.deepEqual(parseNavigation(JSON.stringify(state)), state);
});

test("closing the active tab selects its neighbour and closing the last tab clears selection", () => {
  let state = navigate(initialNavigation(), { type: "open", id: "strategy-studio" });
  state = navigate(state, { type: "close", id: "market-explorer" });
  assert.equal(state.workspaces.research.active, "strategy-studio");
  state = navigate(state, { type: "close", id: "strategy-studio" });
  assert.deepEqual(state.workspaces.research, { open: [], active: null });
  assert.deepEqual(parseNavigation(JSON.stringify(state)), state);
});

test("saved navigation can reject foreign, repeated and missing active IDs", () => {
  const entries = [
    { open: ["market-explorer", "market-explorer"], active: "market-explorer" },
    { open: ["results"], active: "results" },
    { open: ["market-explorer"], active: "strategy-studio" },
    { open: ["market-explorer"], active: null },
    { open: ["removed-document"], active: "removed-document" },
  ];
  for (const entry of entries) {
    const state = initialNavigation();
    state.workspaces.research = entry;
    assert.equal(parseNavigation(JSON.stringify(state)), null);
  }
  assert.equal(parseNavigation("invalid"), null);
  assert.equal(parseNavigation(JSON.stringify({ ...initialNavigation(), version: 2 })), null);
});

test("review opens the research command centre alongside Results and reopens either tab", () => {
  let state = navigate(initialNavigation(), { type: "switch", workspace: "review" });
  assert.equal(state.workspaces.review.active, "results");
  state = navigate(state, { type: "open", id: "research-command-centre" });
  assert.deepEqual(state.workspaces.review, {
    open: ["results", "research-command-centre"], active: "research-command-centre",
  });
  assert.deepEqual(parseNavigation(JSON.stringify(state)), state);
  state = navigate(state, { type: "open", id: "results" });
  assert.deepEqual(state.workspaces.review.open, ["results", "research-command-centre"]);
  assert.equal(state.workspaces.review.active, "results");
});


test("historical replay belongs to Research and restores independently of Results", () => {
  let state = navigate(initialNavigation(), { type: "open", id: "historical-replay" });
  assert.equal(state.workspaces.research.active, "historical-replay");
  state = navigate(state, { type: "switch", workspace: "review" });
  assert.equal(state.workspaces.review.active, "results");
  assert.deepEqual(parseNavigation(JSON.stringify(state)), state);
});

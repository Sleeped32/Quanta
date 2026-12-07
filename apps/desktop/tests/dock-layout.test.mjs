import assert from "node:assert/strict";
import test from "node:test";
import { layoutKey, parseLayout, serializeLayout } from "../src/workspace/layout.ts";

const explorer = "workspace-explorer";
const document = "workspace-document";
const inspector = "workspace-inspector";
const leaf = (id, views, activeView, size) => ({ type: "leaf", data: { id, views, activeView }, size });

function snapshot() {
  return {
    grid: {
      width: 900, height: 420, orientation: "HORIZONTAL",
      root: { type: "branch", data: [
        leaf("a", [explorer], explorer, 210),
        leaf("b", [inspector, document], document, 690),
      ] },
    },
    panels: Object.fromEntries([explorer, document, inspector].map((id) => [id, { id, contentComponent: id }])),
    activeGroup: "b",
  };
}

test("per-workspace keys and round trip retain pane arrangement and active group", () => {
  assert.notEqual(layoutKey("research"), layoutKey("review"));
  const saved = snapshot();
  const layout = parseLayout(serializeLayout(saved));
  assert.deepEqual(layout.grid, saved.grid);
  assert.equal(layout.activeGroup, "b");
  assert.deepEqual(Object.keys(layout.panels).sort(), [document, explorer, inspector].sort());
});

test("restoring uses the trusted pane catalog rather than persisted presentation or parameters", () => {
  const saved = snapshot();
  Object.assign(saved.panels[document], { title: "Spoofed", params: { arbitrary: "data" }, tabComponent: "other" });
  Object.assign(saved.grid.root.data[1].data, { hideHeader: true });
  const layout = parseLayout(serializeLayout(saved));
  assert.equal(layout.panels[document].title, "Documents");
  assert.equal(layout.panels[document].params, undefined);
  assert.equal(layout.panels[document].tabComponent, undefined);
  assert.equal(layout.grid.root.data[1].data.hideHeader, undefined);
});

test("rejects broken and unsafe layouts before restoring", () => {
  const reject = (edit) => {
    const value = snapshot();
    edit(value);
    assert.throws(() => parseLayout(JSON.stringify({ version: 1, layout: value })));
  };
  reject((layout) => { layout.panels[explorer].contentComponent = "elsewhere"; });
  reject((layout) => { layout.grid.root.data[1].data.views.push(explorer); });
  reject((layout) => { layout.grid.root.data[1].data.views.shift(); });
  reject((layout) => { layout.grid.root.data[1].data.activeView = explorer; });
  reject((layout) => { layout.grid.root.data[1].data.id = "a"; });
  reject((layout) => { layout.grid.root.data[1].size = -1; });
  reject((layout) => { layout.activeGroup = "missing"; });
  reject((layout) => { layout.floatingGroups = [{}]; });
  reject((layout) => { layout.grid.maximizedNode = { location: [30] }; });
  assert.throws(() => parseLayout("{bad"));
  assert.throws(() => parseLayout(JSON.stringify({ version: 2, layout: snapshot() })));
});

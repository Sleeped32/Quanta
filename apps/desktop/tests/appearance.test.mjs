import assert from "node:assert/strict";
import test from "node:test";
import {
  APPEARANCE_KEY, applyAppearance, defaultAppearance, readAppearance, writeAppearance,
} from "../src/appearance/settings.ts";

function storage(initial = []) {
  const entries = new Map(initial);
  return {
    getItem: (key) => entries.get(key) ?? null,
    setItem: (key, value) => entries.set(key, value),
  };
}

test("a fresh profile applies the Nord Research and Comfortable defaults", () => {
  const appearance = readAppearance(storage());
  assert.deepEqual(appearance, { version: 1, theme: "nord-research", density: "comfortable" });
  const root = { dataset: { workspace: "review" } };
  applyAppearance(root, appearance);
  assert.deepEqual(root.dataset, { theme: "nord-research", density: "comfortable", workspace: "review" });
});

test("saved appearance restores separately from document and pane state and can reset", () => {
  const other = [
    ["quanta.workspace.navigation", "nav-snapshot"],
    ["quanta.workspace.layout.research", "dock-snapshot"],
  ];
  const profile = storage(other);
  const changed = { version: 1, theme: "nord-research-light", density: "compact" };
  assert.equal(writeAppearance(changed, profile), true);
  assert.deepEqual(readAppearance(profile), changed);
  const root = { dataset: {} };
  applyAppearance(root, readAppearance(profile));
  assert.deepEqual(root.dataset, { theme: "nord-research-light", density: "compact" });
  assert.equal(writeAppearance(defaultAppearance, profile), true);
  assert.deepEqual(readAppearance(profile), defaultAppearance);
  for (const [key, value] of other) assert.equal(profile.getItem(key), value);
});

test("malformed, oversized and unsupported snapshots fall back to defaults", () => {
  for (const raw of ["{bad", "null", "[]", " ".repeat(2049), JSON.stringify({ version: 2, theme: "nord-research-light", density: "compact" })]) {
    assert.deepEqual(readAppearance(storage([[APPEARANCE_KEY, raw]])), defaultAppearance);
  }
});

test("valid preferences survive an unknown value in the other field", () => {
  assert.deepEqual(
    readAppearance(storage([[APPEARANCE_KEY, JSON.stringify({ version: 1, theme: "removed-theme", density: "compact" })]])),
    { ...defaultAppearance, density: "compact" },
  );
  assert.deepEqual(
    readAppearance(storage([[APPEARANCE_KEY, JSON.stringify({ version: 1, theme: "nord-research-light", density: "unknown" })]])),
    { ...defaultAppearance, theme: "nord-research-light" },
  );
});

test("unavailable storage preserves usable defaults and reports unsuccessful writes", () => {
  const denied = () => { throw new Error("Storage access denied"); };
  const profile = { getItem: denied, setItem: denied };
  assert.deepEqual(readAppearance(profile), defaultAppearance);
  assert.equal(writeAppearance(defaultAppearance, profile), false);
  assert.deepEqual(readAppearance(null), defaultAppearance);
  assert.equal(writeAppearance(defaultAppearance, null), false);
});

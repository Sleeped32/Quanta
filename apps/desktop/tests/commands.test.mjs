import assert from "node:assert/strict";
import test from "node:test";
import { commands, matchCommands, isPaletteShortcut } from "../src/workspace/commands.ts";

test("commands have unique IDs and can be found by name or context", () => {
  assert.equal(new Set(commands.map(({ id }) => id)).size, commands.length);
  assert.deepEqual(matchCommands("  REVIEW results ").map(({ id }) => id), ["document:results"]);
  assert.deepEqual(matchCommands("command centre").map(({ id }) => id), ["document:research-command-centre"]);
  assert.deepEqual(matchCommands("preferences").map(({ id }) => id), ["settings"]);
  assert.deepEqual(matchCommands("no matching command"), []);
  assert.equal(matchCommands("").length, commands.length);
});

test("the palette accepts only the exact shortcut and ignores composition and repeats", () => {
  const shortcut = { key: "K", ctrlKey: true };
  assert.equal(isPaletteShortcut(shortcut), true);
  for (const flag of ["altKey", "shiftKey", "metaKey", "isComposing", "repeat", "defaultPrevented"]) {
    assert.equal(isPaletteShortcut({ ...shortcut, [flag]: true }), false);
  }
  assert.equal(isPaletteShortcut({ key: "k", ctrlKey: false }), false);
});

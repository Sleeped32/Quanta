import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { parseMessage } from "../src/ipc.ts";

const cases = JSON.parse(readFileSync(new URL("../fixtures/ipc-v1.json", import.meta.url), "utf8"));
for (const { name, valid, message, canonical = message } of cases) {
  test(name, () => {
    if (valid) {
      assert.deepEqual(parseMessage(message), canonical);
    } else {
      assert.throws(() => parseMessage(message), TypeError);
    }
  });
}

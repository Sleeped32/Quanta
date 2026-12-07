import assert from "node:assert/strict";
import test from "node:test";
import { failureFor } from "../src/runtime/failures.ts";

test("recovery messages come from a fixed catalog and never display external error text", () => {
  const sample = "Bearer synthetic-private-marker";
  for (const code of ["uiRenderFailed", "uiOperationFailed", sample, { message: sample }, null, "toString"]) {
    assert.equal(failureFor(code).title.includes(sample), false);
    assert.equal(failureFor(code).recovery.includes(sample), false);
  }
  assert.match(failureFor("uiRenderFailed").recovery, /Restore workspace/);
  assert.match(failureFor("uiOperationFailed").recovery, /Retry/);
  assert.equal(failureFor(sample), failureFor("uiOperationFailed"));
});

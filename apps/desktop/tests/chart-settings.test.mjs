import assert from "node:assert/strict";
import test from "node:test";
import { defaults, readSettings, saveSettings } from "../src/market/chartSettings.ts";

test("chart presets survive serialization and reject corrupt or unsupported settings", () => {
  const values = new Map();
  Object.defineProperty(globalThis, "localStorage", {configurable:true, value:{
    getItem: key => values.get(key) ?? null,
    setItem: (key,value) => values.set(key,value),
  }});
  try {
    const custom = {...defaults, view:"Area", period:50, volume:false, comparison:{metric:"bollinger_lower", period:10}};
    saveSettings("template", custom);
    assert.deepEqual(readSettings("template"), {...custom, version:1});
    saveSettings("legacy", defaults);
    assert.deepEqual(readSettings("legacy"), {...defaults, version:1});
    for (const invalid of ["{",
      JSON.stringify({...custom, version:2}),
      JSON.stringify({...custom, period:0, version:1}),
      JSON.stringify({...custom, comparison:{metric:"bogus", period:10}, version:1}),
      JSON.stringify({...custom, comparison:{metric:"sma", period:0}, version:1}),
    ]) {
      values.set("template",invalid);
      assert.equal(readSettings("template"),undefined);
    }
  } finally { delete globalThis.localStorage; }
});

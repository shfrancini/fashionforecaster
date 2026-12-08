// AI-assisted implementation; see ATTRIBUTION.md.
import test from "node:test";
import assert from "node:assert/strict";
import { dateTickIndices } from "../web/chart-axis.mjs";
test("date labels reserve room for the final forecast month", () => {
  for (let count = 2; count <= 300; count++) {
    const ticks = dateTickIndices(count);
    assert.equal(ticks[0], 0);
    assert.equal(ticks.at(-1), count - 1);
    for (let i = 1; i < ticks.length; i++)
      assert.ok(((ticks[i] - ticks[i - 1]) * 928) / (count - 1) >= 100);
  }
  assert.deepEqual(dateTickIndices(0), []);
  assert.deepEqual(dateTickIndices(1), [0]);
});

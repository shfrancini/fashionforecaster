// AI-assisted implementation; see ATTRIBUTION.md.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { availableForecasts, historyThrough } from "../web/forecast-date.mjs";
const data = JSON.parse(
  fs.readFileSync(new URL("../web/data/unified-styles.json", import.meta.url)),
);
test("historical choices follow validation and use training targets available at the origin", () => {
  for (const d of data.audit.definitions) {
    const c = data.cohorts[d.cohort],
      rows = data.predictions.filter((r) => r.style_id === d.id);
    for (const h of [1, 3])
      for (const mode of ["history", "cross_source", "context"]) {
        const choices = availableForecasts(
          rows,
          h,
          c.selections[h]["primary_" + mode],
          c.evaluation.validation_targets.split("–")[1],
        );
        assert.equal(choices[0].block, "future");
        assert.ok(choices.some((r) => r.block === "test"));
        for (const r of choices)
          if (r.max_training_target)
            assert.ok(
              r.max_training_target.slice(0, 10) <= r.origin.slice(0, 10),
            );
      }
  }
});
test("observations stop at origin until outcome is revealed", () => {
  const rows = [
    { month: "2017-01-01" },
    { month: "2017-02-01" },
    { month: "2017-03-01" },
    { month: "2017-04-01" },
  ];
  assert.equal(
    historyThrough(rows, "2017-01-01", "2017-03-01", false).length,
    1,
  );
  assert.equal(
    historyThrough(rows, "2017-01-01", "2017-03-01", true).length,
    3,
  );
});

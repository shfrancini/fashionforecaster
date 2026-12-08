// AI-assisted implementation; see ATTRIBUTION.md.
// Verify active UI semantics against all source/model/horizon combinations.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import {
  assessmentFor,
  assessmentText,
  changeText,
} from "../web/product-core.mjs";
const data = JSON.parse(
  fs.readFileSync(new URL("../web/data/unified-styles.json", import.meta.url)),
);
const assessments = JSON.parse(
  fs.readFileSync(
    new URL("../web/data/forecast-assessments.json", import.meta.url),
  ),
);
test("all active UI assessments identify the selected forecast, units and matched reference", () => {
  const predictions = new Map(
    data.predictions
      .filter((p) => p.block === "future")
      .map((p) => [[p.style_id, p.horizon, p.method].join("|"), p]),
  );
  for (const d of data.audit.definitions)
    for (const h of [1, 3])
      for (const approach of ["history", "cross_source", "context"]) {
        const a = assessmentFor(data, assessments, d.id, h, approach),
          p = predictions.get([d.id, h, a.method].join("|"));
        assert.equal(a.target, p.target.slice(0, 7));
        assert.equal(a.prediction, p.prediction);
        assert.equal(a.current, p.current);
        assert.equal(a.cohort, d.cohort);
        assert.equal(a.measurement, d.measurement);
        const text = assessmentText(a);
        assert.ok(text.includes(a.test_MAE.toFixed(2)));
        assert.ok(text.includes(a.unit));
        assert.ok(text.includes("unscored"));
        assert.equal(
          text.startsWith("Lower historical error"),
          a.beats_reference,
        );
      }
});
test("worse comparisons use higher error without negative reductions; zero references are handled", () => {
  assert.equal(changeText(10, 12), "20.0% higher");
  assert.equal(changeText(10, 8), "20.0% lower");
  assert.equal(changeText(0, 2), "higher");
  assert.equal(changeText(0, 0), "unchanged");
});
test("stale assessments are rejected rather than shown with another model", () => {
  const stale = structuredClone(assessments);
  stale.records[0].method = "unrelated-model";
  const r = stale.records[0];
  assert.throws(
    () => assessmentFor(data, stale, r.style_id, r.horizon, r.approach),
    /stale/,
  );
  const wrongNumber = structuredClone(assessments);
  wrongNumber.records[0].prediction += 1;
  const x = wrongNumber.records[0];
  assert.throws(
    () => assessmentFor(data, wrongNumber, x.style_id, x.horizon, x.approach),
    /stale/,
  );
});

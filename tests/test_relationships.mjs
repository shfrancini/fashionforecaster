// AI-assisted implementation; see ATTRIBUTION.md.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import {
  relationshipAnswer,
  rankedRelationships,
} from "../web/relationships.mjs";
import { calculatedAnswer } from "../web/overview-chat.mjs";
const read = (f) =>
  JSON.parse(fs.readFileSync(new URL("../web/data/" + f, import.meta.url)));
const e = read("relationship-evidence.json"),
  data = read("unified-styles.json"),
  assessments = read("forecast-assessments.json");
test("strongest correlation produces a measured comparison and no invented winner", () => {
  const paragraphs = calculatedAnswer(
    data,
    assessments,
    "Overall, which fashion item has strongest correlation to geopolitical or economic conditions?",
    1,
    "context",
    null,
    e,
  );
  assert.ok(paragraphs[0].text.includes("does not establish a robust winner"));
  assert.ok(
    paragraphs[1].text.includes(
      rankedRelationships(e)[0].adjusted_r.toFixed(2),
    ),
  );
  assert.ok(
    paragraphs.every((p) => p.source === "data/relationship-evidence.json"),
  );
});
test("focused relationships retain selected source; short histories excluded", () => {
  const id = data.audit.definitions.find(
    (d) => d.cohort === "combined_outfits",
  ).id;
  const short = {
    ...e,
    records: e.records
      .filter((r) => r.style_id === id)
      .map((r) => ({ ...r, adjusted_r: null, n_changes: 20 })),
  };
  const result = relationshipAnswer(
    short,
    "Which indicator has strongest correlation?",
    id,
  );
  assert.ok(result[0].text.includes("not enough eligible history"));
  assert.equal(rankedRelationships(short, id).length, 0);
  assert.equal(
    relationshipAnswer(e, "What event caused this in 2014?", id),
    null,
  );
});
test("correlation and forecast usefulness remain distinct", () => {
  const r = calculatedAnswer(
    data,
    assessments,
    "Does world context improve accuracy?",
    1,
    "context",
    null,
    e,
  );
  const groups = Object.values(data.cohorts),
    improved = groups.filter(
      (c) =>
        c.metrics.find(
          (m) =>
            m.horizon === 1 &&
            m.block === "test" &&
            m.method === "ridge:context",
        ).MAE <
        c.metrics.find(
          (m) =>
            m.horizon === 1 &&
            m.block === "test" &&
            m.method === "ridge:cross_source",
        ).MAE,
    ).length;
  assert.ok(r[0].text.includes(improved + " of " + groups.length));
  assert.ok(r[0].text.includes("not correlation"));
  for (const c of Object.values(data.cohorts))
    assert.ok(
      r.some(
        (p) =>
          p.text.startsWith(c.audit.collection) && p.text.includes("reference"),
      ),
    );
});

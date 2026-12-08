// AI-assisted implementation; see ATTRIBUTION.md.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { calculatedAnswer, namedStyle } from "../web/overview-chat.mjs";
const data = JSON.parse(
  fs.readFileSync(new URL("../web/data/unified-styles.json", import.meta.url)),
);
const assessments = JSON.parse(
  fs.readFileSync(
    new URL("../web/data/forecast-assessments.json", import.meta.url),
  ),
);
test("overview covers each source without inventing a combined measurement", () => {
  const r = calculatedAnswer(
    data,
    assessments,
    "Summarize all available data",
    1,
    "context",
  );
  for (const c of Object.values(data.cohorts))
    assert.ok(
      r.some(
        (p) =>
          p.text.includes(c.audit.collection) &&
          p.text.includes(c.audit.first_month.slice(0, 7)),
      ),
    );
  assert.ok(r[0].text.includes(String(data.audit.definitions.length)));
  assert.equal(namedStyle(data, "What is the overall outlook?"), undefined);
  assert.equal(
    namedStyle(data, "What about mini skirts?").category,
    "Mini Skirt",
  );
});
test("overview model comparisons use matched source-level error values", () => {
  for (const h of [1, 3]) {
    const r = calculatedAnswer(
      data,
      assessments,
      "Does world context improve accuracy?",
      h,
      "context",
    );
    for (const c of Object.values(data.cohorts)) {
      const p = r.find(
        (p) =>
          p.text.startsWith(c.audit.collection) &&
          p.text.includes("matched Ridge tests"),
      );
      assert.ok(p);
      for (const features of ["history", "cross_source", "context"])
        assert.ok(
          p.text.includes(
            c.metrics
              .find(
                (m) =>
                  m.horizon === h &&
                  m.block === "test" &&
                  m.method === "ridge:" + features,
              )
              .MAE.toFixed(2),
          ),
        );
    }
  }
});
test("dated outfit event questions report available history and event-catalog limits", () => {
  const d = data.audit.definitions.find(
    (d) => d.cohort === "combined_outfits" && d.attribute === "major_color",
  );
  const q = "what global event correlates to the color palette in 2014";
  const r = calculatedAnswer(data, assessments, q, 1, "context", d.id);
  const obs = data.observations.filter(
    (o) => o.style_id === d.id && o.month.startsWith("2014"),
  );
  assert.ok(
    r[0].text.includes(
      (obs.reduce((s, o) => s + o.share_pct, 0) / obs.length).toFixed(1) + "%",
    ),
  );
  assert.ok(r[0].text.includes(obs.length + " monthly"));
  assert.ok(r[1].text.includes("not a dated global-event catalog"));
  const missing = calculatedAnswer(
    data,
    assessments,
    q.replace("2014", "2005"),
    1,
    "context",
    d.id,
  );
  assert.ok(
    missing[0].text.includes(
      data.cohorts[d.cohort].audit.first_month.slice(0, 7) +
        "–" +
        data.cohorts[d.cohort].audit.last_month.slice(0, 7),
    ),
  );
  assert.ok(missing[0].text.includes("no 2005 observations"));
});
test("ordinary focused questions stay with the original assistant; overview dates are not fabricated", () => {
  assert.equal(
    calculatedAnswer(
      data,
      assessments,
      "What is its outlook?",
      1,
      "context",
      "us_directions:couture",
    ),
    null,
  );
  assert.ok(
    calculatedAnswer(
      data,
      assessments,
      "What was the trend in 2005?",
      1,
      "context",
    )[0].text.includes("cannot"),
  );
  const r = calculatedAnswer(
    data,
    assessments,
    "What changes are projected across all styles?",
    3,
    "context",
  );
  assert.equal(r.length, Object.keys(data.cohorts).length + 1);
  assert.ok(r.at(-1).text.includes("unscored"));
});

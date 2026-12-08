// AI-assisted implementation; see ATTRIBUTION.md.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import {
  focusedAnswer,
  matchedErrors,
  correlationsThrough,
} from "../web/focused-chat.mjs";
const data = JSON.parse(
  fs.readFileSync(new URL("../web/data/unified-styles.json", import.meta.url)),
);
const base = {
  styleId: "us_denim:skinny_jeans",
  horizon: 1,
  approach: "context",
  origin: "2023-10-01",
  revealed: false,
};
const answer = (q, c = base) =>
  focusedAnswer(data, q, c)
    .map((p) => p.text)
    .join(" ");
test("the reported question compares matched errors instead of repeating the forecast", () => {
  for (const horizon of [1, 3]) {
    const a = matchedErrors(
      data,
      base.styleId,
      horizon,
      "ridge:context",
      "ridge:cross_source",
      base.origin,
    );
    const text = answer("Does world context improve accuracy?", {
      ...base,
      horizon,
    });
    assert.ok(text.includes(a.model.toFixed(2)));
    assert.ok(text.includes(a.reference.toFixed(2)));
    assert.ok(text.includes(a.n + " completed test months"));
    assert.ok(text.includes("2023-10"));
    assert.ok(!text.includes("Historical mode provides"));
    assert.ok(!text.includes("forecast for"));
  }
});
test("latest-data answers reproduce the full-study denim errors", () => {
  const text = answer("Does world context improve accuracy?", {
    ...base,
    origin: "2026-11-01",
  });
  assert.ok(text.includes("4.08"));
  assert.ok(text.includes("3.90"));
  assert.ok(text.includes("4.4% lower"));
  const three = answer("Does world context improve accuracy?", {
    ...base,
    horizon: 3,
    origin: "2026-11-01",
  });
  assert.ok(three.includes("7.18"));
  assert.ok(three.includes("7.23"));
  assert.ok(three.includes("0.7% higher"));
});
test("correlations respect the cutoff and remain available with history-only forecasts", () => {
  const rows = correlationsThrough(data, base.styleId, base.origin);
  assert.ok(rows.length);
  for (const r of rows) assert.ok(r.end <= "2023-10");
  const text = answer(
    "Which indicators have the strongest correlation with this style?",
    { ...base, approach: "history" },
  );
  assert.ok(text.includes("r ="));
  assert.ok(text.includes("Through 2023-10"));
  assert.ok(!text.includes("forecast for"));
});
test("future observations and evaluation outcomes cannot affect selected-date answers", () => {
  const modified = {
    ...data,
    observations: data.observations.map((r) =>
      r.month.slice(0, 7) > "2023-10" ? { ...r, share_pct: 999 } : r,
    ),
    predictions: data.predictions.map((r) =>
      r.target.slice(0, 7) > "2023-10"
        ? { ...r, actual: 999, prediction: 999 }
        : r,
    ),
    cohorts: Object.fromEntries(
      Object.entries(data.cohorts).map(([id, c]) => [
        id,
        {
          ...c,
          macro: c.macro.map((r) =>
            r.month.slice(0, 7) > "2023-10"
              ? Object.fromEntries(
                  Object.entries(r).map(([k, v]) => [
                    k,
                    k === "month" ? v : 999,
                  ]),
                )
              : r,
          ),
        },
      ]),
    ),
  };
  for (const q of [
    "Does world context improve accuracy?",
    "Which indicators have the strongest correlation with this style?",
  ])
    assert.deepEqual(
      focusedAnswer(modified, q, base),
      focusedAnswer(data, q, base),
    );
});
test("reveal affects only outcome answers, not the prediction", () => {
  const hidden = answer("What is its forecast?");
  assert.ok(!hidden.includes("recorded outcome"));
  const shown = answer("What is its forecast?", { ...base, revealed: true });
  assert.ok(shown.includes("recorded outcome was 28.0"));
  assert.ok(hidden.includes("28.8"));
  assert.ok(shown.includes("28.8"));
});
test("history and reliability questions produce distinct evidence and unknowns do not fabricate", () => {
  assert.ok(answer("How reliable is it?").includes("simple forecast"));
  assert.ok(
    answer("How has interest changed since 2020?").includes(
      "monthly observations",
    ),
  );
  assert.ok(answer("What event caused this?").includes("no event-attribution"));
  assert.ok(
    answer("What is my favorite outfit?").includes(
      "don’t have a supported answer",
    ),
  );
});

// AI-assisted implementation; see ATTRIBUTION.md.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { displayData, displayText } from "../web/display.mjs";
const read = (p) => fs.readFileSync(new URL(p, import.meta.url), "utf8");
const html = read("../web/index.html");
test("active scripts reference elements present in the interface", () => {
  const ids = new Set([...html.matchAll(/id="([^"]+)"/g)].map((m) => m[1]));
  for (const file of ["unified-styles.js", "broad-nav.js"]) {
    const script = read("../web/" + file);
    const used = [
      ...script.matchAll(/\$\(["']#([\w-]+)["']\)|getElementById\(["']([\w-]+)["']\)/g),
    ].map((m) => m[1] || m[2]);
    for (const id of used) assert.ok(ids.has(id), file + ": " + id);
  }
});
test("presentation labels preserve numerical evidence and source identities", () => {
  const raw = JSON.parse(read("../web/data/unified-styles.json")),
    view = displayData(raw);
  assert.deepEqual(view.observations, raw.observations);
  assert.deepEqual(view.predictions, raw.predictions);
  for (const [id, c] of Object.entries(raw.cohorts)) {
    assert.deepEqual(view.cohorts[id].metrics, c.metrics);
    assert.deepEqual(view.cohorts[id].macro, c.macro);
  }
  assert.deepEqual(
    view.audit.definitions.map((d) => d.id),
    raw.audit.definitions.map((d) => d.id),
  );
  assert.ok(!view.audit.definitions.some((d) => /barcelona/i.test(d.location)));
  assert.equal(
    displayText("GeoStyle Barcelona Flickr"),
    "International photo sample",
  );
});
test("welcome explains measurements and world comparisons follow forecast settings", () => {
  assert.ok(html.includes("an index from 0 to 100"));
  assert.ok(html.includes("What’s trending next?"));
  assert.ok(html.includes('id="chat-launcher"'));
  assert.ok(html.includes('id="chat-panel"'));
  assert.ok(!html.includes('id="show-relationships"'));
  const script = read("../web/unified-styles.js");
  assert.ok(!script.includes("show-relationships"));
  assert.match(script, /relationshipMode\s*=\s*active\s*&&\s*\$\(["']#approach["']\)\.value\s*===\s*["']context["']/);
  assert.ok(!html.includes('data-broad-page="world"'));
  assert.ok(!html.includes('data-broad-page="methods"'));
  assert.ok(!html.includes('data-broad-page="chat"'));
  assert.ok(!html.includes("Research snapshot"));
  assert.ok(!html.includes("site-footer"));
  assert.ok(!html.includes("welcome-purpose"));
});

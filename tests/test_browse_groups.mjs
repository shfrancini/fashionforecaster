// AI-assisted implementation; see ATTRIBUTION.md.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { browseGroups } from "../web/browse-groups.mjs";
const data = JSON.parse(
  fs.readFileSync(new URL("../web/data/unified-styles.json", import.meta.url)),
);
test("browsing groups all searches together without losing source identities or photo signals", () => {
  const groups = browseGroups(data.audit.definitions);
  assert.deepEqual(
    groups.map((g) => g.definitions.length),
    [11, 46],
  );
  assert.ok(groups[0].definitions.some((d) => d.cohort === "us_denim"));
  assert.equal(
    new Set(groups.flatMap((g) => g.definitions.map((d) => d.id))).size,
    data.audit.definitions.length,
  );
  assert.equal(new Set(groups[0].definitions.map((d) => d.cohort)).size, 3);
});

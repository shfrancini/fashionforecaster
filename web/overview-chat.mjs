// AI-assisted implementation; see ATTRIBUTION.md.
// Calculated answers from the same saved evidence as the dashboard.
import { assessmentFor } from "./product-core.mjs";
import { relationshipAnswer } from "./relationships.mjs";
const normalize = (s) =>
  s
    .toLowerCase()
    .replace(/skirts/g, "skirt")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
export function namedStyle(data, question) {
  const q = " " + normalize(question) + " ",
    international = /barcelona|international/i.test(question);
  return data.audit.definitions
    .filter(
      (d) =>
        !["yes", "no", "one layer", "more than 1 color"].includes(
          d.category.toLowerCase(),
        ) &&
        normalize(d.category).length > 3 &&
        q.includes(" " + normalize(d.category) + " "),
    )
    .sort(
      (a, b) =>
        normalize(b.category).length - normalize(a.category).length ||
        Number(
          b.cohort ===
            (international ? "combined_outfits" : "combined_outfits"),
        ) -
          Number(
            a.cohort ===
              (international ? "combined_outfits" : "combined_outfits"),
          ),
    )[0];
}
export function calculatedAnswer(
  data,
  assessments,
  question,
  horizon,
  approach,
  styleId = null,
  relationships = null,
) {
  const association = relationshipAnswer(relationships, question, styleId);
  if (association) return association;
  const q = question.toLowerCase(),
    years = [...new Set(q.match(/\b(?:19|20)\d{2}\b/g) || [])],
    paragraphs = [];
  const add = (text, source = "data/unified-styles.json", detail = false) =>
    paragraphs.push({ text, source, detail });
  if (styleId) {
    if (
      years.length !== 1 ||
      !/global event|\bevent\b|correlat|palette|color/i.test(q) ||
      /forecast|predict|outlook/i.test(q)
    )
      return null;
    const d = data.audit.definitions.find((d) => d.id === styleId),
      c = data.cohorts[d.cohort],
      rows = data.observations.filter(
        (r) => r.style_id === styleId && r.month.startsWith(years[0]),
      );
    if (!rows.length) {
      add(
        `This selected source covers ${c.audit.first_month.slice(0, 7)}–${c.audit.last_month.slice(0, 7)}, so it has no ${years[0]} observations. Choose a year within that range.`,
      );
      return paragraphs;
    }
    const mean = rows.reduce((s, r) => s + r.share_pct, 0) / rows.length;
    add(
      `${d.category} in ${years[0]}: the average of ${rows.length} monthly observations was ${mean.toFixed(1)}${d.measurement === "search" ? " on the relative search index" : "% of labeled outfits in this photo sample"}. This is an unweighted average of monthly values, not a pooled annual population estimate.`,
    );
    if (/event|correlat/i.test(q))
      add(
        "This dataset contains economic and geopolitical indicators, not a dated global-event catalog. It cannot identify a specific event that explains the palette. You can compare the observed style with an indicator on World context; that relationship does not establish an event’s effect.",
      );
    return paragraphs;
  }
  if (
    years.length ||
    /today|live|\bnow\b|caus|hair|sandals|next year/i.test(q)
  ) {
    add(
      "The overview uses saved historical evidence with different dates for each source. It cannot identify current trends, causal event effects, or an all-styles value for a particular year. Name a supported style and year for its recorded history, or ask for an overview of coverage, forecast changes or model accuracy.",
    );
    return paragraphs;
  }
  const groups = Object.entries(data.cohorts);
  if (/accur|reliab|trust|error|better|improv|help|benefit|baseline/i.test(q)) {
    const improved = groups.filter(([, c]) => {
      const m = c.metrics.filter(
        (r) => r.horizon === horizon && r.block === "test",
      );
      return (
        m.find((r) => r.method === "ridge:context").MAE <
        m.find((r) => r.method === "ridge:cross_source").MAE
      );
    });
    add(
      `Adding world context lowered matched Ridge forecast error in ${improved.length} of ${groups.length} source groups at ${horizon} month${horizon === 1 ? "" : "s"}. ${improved.length ? "Improved: " + improved.map(([, c]) => c.audit.collection).join("; ") + "." : ""} This tests prediction, not correlation. Forecast usefulness also requires comparing with simple baselines.`,
    );
    for (const [id, c] of groups) {
      const selection = c.selections[String(horizon)],
        m = c.metrics.filter(
          (r) => r.horizon === horizon && r.block === "test",
        ),
        model = m.find((r) => r.method === selection["primary_" + approach]),
        base = m.find((r) => r.method === selection.reference_baseline);
      if (model && base)
        add(
          `${c.audit.collection}: the validation-selected ${model.method} ${model.MAE < base.MAE ? "beat" : "did not beat"} the ${base.method.replaceAll("_", " ")} reference: ${model.MAE.toFixed(2)} vs ${base.MAE.toFixed(2)} ${c.audit.n_person_instances === null ? "index points" : "percentage points"} average error on matched test targets.`,
          "data/unified-styles.json",
          true,
        );
    }
    for (const [id, c] of groups) {
      const m = c.metrics.filter(
          (r) => r.horizon === horizon && r.block === "test",
        ),
        score = (key) => m.find((r) => r.method === key)?.MAE,
        own = score("ridge:history"),
        shared = score("ridge:cross_source"),
        world = score("ridge:context");
      add(
        `${c.audit.collection}, ${horizon}-month matched Ridge tests: average error ${own.toFixed(2)} using own history, ${shared.toFixed(2)} with shared fashion evidence, and ${world.toFixed(2)} with world context. Units: ${c.audit.n_person_instances === null ? "index points" : "percentage points"}. Test period: ${c.evaluation.test_targets}. Lower is better.`,
        "data/unified-styles.json",
        true,
      );
    }
    add(
      "These matched-family comparisons isolate the input additions; they are not necessarily the validation-selected model. Do not average errors across sources or interpret historical error as a confidence interval.",
    );
    return paragraphs;
  }
  if (/world|econom|politic|\bevent\b|inflation|unemployment/i.test(q)) {
    add(
      "The tool tests whether earlier economic and geopolitical indicators help forecast fashion measurements. It uses indicator observations and changes lagged by two months; it does not contain a catalog of specific events or identify causal event effects.",
    );
    for (const [, c] of groups)
      add(
        `${c.audit.collection}: ${Object.values(c.audit.context_names || { risk: "Global geopolitical risk", policy: "Global economic policy uncertainty", employment: "Spain unemployment" }).join(", ")}.`,
      );
    add(
      "Ask “Does world context improve accuracy?” for the matched historical error comparison.",
    );
    return paragraphs;
  }
  if (/forecast|outlook|ris|grow|fall|declin|chang|trend/i.test(q)) {
    for (const [id, c] of groups) {
      const definitions = data.audit.definitions.filter((d) => d.cohort === id),
        ranked = definitions
          .map((d) => ({
            d,
            a: assessmentFor(data, assessments, d.id, horizon, approach),
          }))
          .sort(
            (a, b) =>
              b.a.prediction - b.a.current - (a.a.prediction - a.a.current),
          ),
        hi = ranked[0],
        lo = ranked.at(-1),
        fmt = (x) =>
          `${x.d.attribute.replaceAll("_", " ")} / ${x.d.category}: ${x.a.prediction - x.a.current >= 0 ? "+" : ""}${(x.a.prediction - x.a.current).toFixed(1)} ${x.a.unit}`;
      add(
        `${c.audit.collection}, ${horizon}-month saved projections from ${c.audit.last_month.slice(0, 7)}: ${hi.a.prediction > hi.a.current ? "largest projected increase" : "least projected decline"} ${fmt(hi)}; ${lo.a.prediction < lo.a.current ? "largest projected decrease" : "smallest projected increase"} ${fmt(lo)}. Target month ${hi.a.target}.`,
        "data/forecast-assessments.json",
      );
    }
    add(
      "These are changes in each source measurement, not rankings of absolute popularity. Search exports are normalized separately; outfit labels and populations differ. All projections are historical and unscored.",
    );
    return paragraphs;
  }
  if (
    /overview|summari|summary|cover|data|available|contain|include|measure|what can|what.*show/i.test(
      q,
    )
  ) {
    add(
      `The catalog contains ${data.audit.definitions.length} source-specific signals. It keeps search interest and outfit shares separate.`,
    );
    for (const [id, c] of groups)
      add(
        `${c.audit.collection}: ${data.audit.definitions.filter((d) => d.cohort === id).length} ${data.audit.definitions.filter((d) => d.cohort === id).length === 1 ? "signal" : "signals"}, ${c.audit.first_month.slice(0, 7)}–${c.audit.last_month.slice(0, 7)}; ${c.audit.n_person_instances === null ? "relative search index (0–100), not clothing adoption" : "percentage of labeled outfits in this photo collection, not national adoption"}.`,
      );
    add(
      "Ask about projected changes, model accuracy, or world context across the sources. Name a style such as “mini skirt” to move into its detailed assistant.",
    );
    return paragraphs;
  }
  add(
    "I can calculate an overview of data coverage, projected changes, model accuracy and world-context inputs from the saved evidence. For a more specific question, name a supported style, such as mini skirt or skinny jeans.",
  );
  return paragraphs;
}

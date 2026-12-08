// AI-assisted implementation; see ATTRIBUTION.md.
// Shared explanations for the relationship explorer and calculated chat.
export const number = (v) =>
  Number.isFinite(v) ? v.toFixed(2) : "unavailable";
export function rankedRelationships(
  evidence,
  styleId = null,
  indicator = null,
) {
  return (evidence?.records || [])
    .filter(
      (r) =>
        (!styleId || r.style_id === styleId) &&
        (!indicator || r.indicator === indicator) &&
        Number.isFinite(r.adjusted_r),
    )
    .sort((a, b) => Math.abs(b.adjusted_r) - Math.abs(a.adjusted_r));
}
export function relationshipText(r) {
  if (!r) return "No eligible relationship is available for this selection.";
  const prefix = `${r.attribute.replaceAll("_", " ")} / ${r.style} (${r.collection}) and ${r.indicator_name}, ${r.start}–${r.end}: `;
  if (!Number.isFinite(r.adjusted_r))
    return (
      prefix +
      `raw correlation ${number(r.raw_r)} across ${r.n_levels} months. The adjusted check requires at least 48 monthly changes with variation; this history is too short or constant. It is excluded from the adjusted ranking.`
    );
  return (
    prefix +
    `raw correlation ${number(r.raw_r)}; correlation of seasonally adjusted monthly changes ${number(r.adjusted_r)} across ${r.n_changes} changes. ` +
    `First half ${number(r.first_half_r)}, second half ${number(r.second_half_r)}: ${r.stable ? "the direction agrees in both halves" : "the direction is not consistent in both halves"}. ` +
    `Multiple-comparison adjusted q = ${number(r.q)}. ${r.passes_screen ? "Passes the exploratory screen (q ≤ 0.05 and matching directions)." : "Does not pass the exploratory screen (q ≤ 0.05 and matching directions required)."}`
  );
}
export function relationshipAnswer(evidence, question, styleId = null) {
  if (
    !evidence ||
    !/correlat|relationship|associat|move together|moves together|strongest.*(?:econom|geopolit)/i.test(
      question,
    )
  )
    return null;
  if (
    /\b(?:19|20)\d{2}\b|caus|\bevent\b|\bwar\b|\belection\b|hair|sandals|today|live|\bnow\b/i.test(
      question,
    )
  )
    return null;
  if (
    /overall|across all|all styles|which styles|which fashion item/i.test(
      question,
    )
  )
    styleId = null;
  let pool = (evidence.records || []).filter(
    (r) => !styleId || r.style_id === styleId,
  );
  const indicators = [...new Set(pool.map((r) => r.indicator))];
  const mentioned = indicators.filter((key) =>
    new RegExp(
      key.includes("unemployment")
        ? "unemployment"
        : key.includes("inflation")
          ? "inflation"
          : key.includes("geopolitical")
            ? "geopolitical risk"
            : key.includes("trade")
              ? "trade policy"
              : key.includes("policy")
                ? "policy uncertainty"
                : "^$",
      "i",
    ).test(question),
  );
  if (mentioned.length)
    pool = pool.filter((r) => mentioned.includes(r.indicator));
  const ranked = rankedRelationships({ records: pool }),
    source = "data/relationship-evidence.json",
    out = [];
  const add = (text, detail = false) => out.push({ text, source, detail });
  if (!ranked.length) {
    add(
      "There is not enough eligible history for an adjusted relationship comparison in this selection. At least 48 monthly changes and variation are required.",
    );
    if (pool[0]) add(relationshipText(pool[0]));
    return out;
  }
  const passing = ranked.filter((r) => r.passes_screen);
  add(
    `${passing.length} of ${ranked.length} eligible pairs in this selection pass the exploratory screen. ${passing.length ? "Passing the screen is a reason to investigate, not confirmation of a causal effect." : "The saved evidence does not establish a robust winner."} The following are the largest measured associations by absolute adjusted correlation, not rankings of proven effects.`,
  );
  const lead = ranked[0];
  add(
    `Largest measured association: ${lead.attribute.replaceAll("_", " ")} / ${lead.style} and ${lead.indicator_name} (${lead.collection}). Adjusted correlation ${number(lead.adjusted_r)}; raw correlation ${number(lead.raw_r)}. ${lead.passes_screen ? "It passes the exploratory checks, but still needs independent validation." : "It does not survive all checks, so it should not be treated as a dependable relationship."}`,
  );
  for (const r of ranked.slice(0, 3)) add(relationshipText(r), true);
  add(
    `The correction covers all ${evidence.tested_pairs} eligible pairs in the catalog. Monthly differencing removes linear level trends, and calendar-month means remove recurring seasonal changes. Circular-shift tests approximately preserve temporal dependence, but depend on stationarity. These are exploratory same-month associations, not evidence that an indicator predicts a style. Ask “Does world context improve accuracy?” for the separate forecast test.`,
    true,
  );
  return out;
}

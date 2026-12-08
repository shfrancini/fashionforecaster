// AI-assisted implementation; see ATTRIBUTION.md.
import { changeText, referenceDescription } from "./product-core.mjs";
const month = (d) => d.slice(0, 7),
  fmt = (n) => (Number.isFinite(n) ? n.toFixed(2) : "unavailable");
const source = "data/unified-styles.json";
export function pearson(pairs) {
  if (pairs.length < 3) return null;
  const x = pairs.reduce((s, p) => s + p[0], 0) / pairs.length,
    y = pairs.reduce((s, p) => s + p[1], 0) / pairs.length;
  let sum = 0,
    a = 0,
    b = 0;
  for (const [p, q] of pairs) {
    sum += (p - x) * (q - y);
    a += (p - x) ** 2;
    b += (q - y) ** 2;
  }
  return a > 1e-15 && b > 1e-15
    ? Math.max(-1, Math.min(1, sum / Math.sqrt(a * b)))
    : null;
}
function residual(rows, key) {
  const sums = new Map();
  for (const r of rows) {
    const m = r.month.slice(5, 7),
      s = sums.get(m) || [0, 0];
    s[0] += r[key];
    s[1]++;
    sums.set(m, s);
  }
  return rows.map(
    (r) =>
      r[key] -
      sums.get(r.month.slice(5, 7))[0] / sums.get(r.month.slice(5, 7))[1],
  );
}
export function correlationsThrough(data, id, cutoff) {
  const d = data.audit.definitions.find((d) => d.id === id),
    c = data.cohorts[d.cohort],
    macro = new Map(
      c.macro
        .filter((r) => month(r.month) <= month(cutoff))
        .map((r) => [month(r.month), r]),
    );
  const observed = data.observations
    .filter((r) => r.style_id === id && month(r.month) <= month(cutoff))
    .sort((a, b) => a.month.localeCompare(b.month));
  return Object.entries(c.audit.context_names || {})
    .map(([indicator, name]) => {
      const pairs = observed
          .filter(
            (r) =>
              Number.isFinite(r.share_pct) &&
              Number.isFinite(macro.get(month(r.month))?.[indicator]),
          )
          .map((r) => ({
            month: month(r.month),
            x: r.share_pct,
            y: macro.get(month(r.month))[indicator],
          })),
        changes = [];
      const serial = (m) => Number(m.slice(0, 4)) * 12 + Number(m.slice(5, 7));
      for (let i = 1; i < pairs.length; i++)
        if (serial(pairs[i].month) - serial(pairs[i - 1].month) === 1)
          changes.push({
            month: pairs[i].month,
            x: pairs[i].x - pairs[i - 1].x,
            y: pairs[i].y - pairs[i - 1].y,
          });
      const a = residual(changes, "x"),
        b = residual(changes, "y");
      return {
        indicator,
        name,
        n: pairs.length,
        start: pairs[0]?.month,
        end: pairs.at(-1)?.month,
        raw: pearson(pairs.map((p) => [p.x, p.y])),
        adjusted:
          changes.length >= 48 ? pearson(a.map((v, i) => [v, b[i]])) : null,
        changes: changes.length,
      };
    })
    .filter((r) => r.raw !== null);
}
export function matchedErrors(data, id, horizon, method, reference, cutoff) {
  const rows = data.predictions.filter(
    (r) =>
      r.style_id === id &&
      r.horizon === horizon &&
      r.block === "test" &&
      month(r.target) <= month(cutoff) &&
      Number.isFinite(r.actual),
  );
  const refs = new Map(
    rows
      .filter((r) => r.method === reference)
      .map((r) => [r.origin + "|" + r.target, r]),
  );
  const pairs = rows
    .filter((r) => r.method === method && refs.has(r.origin + "|" + r.target))
    .map((r) => [r, refs.get(r.origin + "|" + r.target)])
    .sort((a, b) => a[0].target.localeCompare(b[0].target));
  if (!pairs.length) return null;
  return {
    n: pairs.length,
    start: month(pairs[0][0].target),
    end: month(pairs.at(-1)[0].target),
    model:
      pairs.reduce((s, [r]) => s + Math.abs(r.prediction - r.actual), 0) /
      pairs.length,
    reference:
      pairs.reduce((s, [, r]) => s + Math.abs(r.prediction - r.actual), 0) /
      pairs.length,
  };
}
export function focusedAnswer(data, question, context) {
  const d = data.audit.definitions.find((d) => d.id === context.styleId);
  if (!d) return null;
  const c = data.cohorts[d.cohort],
    h = Number(context.horizon),
    selection = c.selections[String(h)],
    method = selection["primary_" + context.approach],
    cutoff = context.origin || c.audit.last_month,
    historical = month(cutoff) < month(c.audit.last_month),
    q = question.toLowerCase(),
    unit = d.measurement === "search" ? "index points" : "percentage points";
  const out = [],
    add = (text, detail = false) => out.push({ text, detail, source });
  const predictions = data.predictions.filter(
    (r) => r.style_id === d.id && r.horizon === h && r.method === method,
  );
  const forecast = predictions.find(
    (r) =>
      month(r.origin) === month(cutoff) &&
      (r.block === "test" || r.block === "future"),
  );
  if (
    /(?:world|context|economic|geopolit|indicator)/i.test(q) &&
    /accur|improv|help|better|worse|hurt|error|benefit|useful/i.test(q)
  ) {
    const a = matchedErrors(
      data,
      d.id,
      h,
      "ridge:context",
      "ridge:cross_source",
      cutoff,
    );
    if (!a) {
      add(
        `There are no completed matched ${h}-month tests for ${d.category} through ${month(cutoff)}. I cannot judge whether world context improved accuracy by that date.`,
      );
      return out;
    }
    add(
      `${d.category}, ${h} month${h === 1 ? "" : "s"} ahead: ${a.model < a.reference ? "yes, adding world context lowered average prediction error" : a.model > a.reference ? "no, adding world context increased average prediction error" : "adding world context left average prediction error unchanged"}. Error was ${fmt(a.reference)} without world indicators and ${fmt(a.model)} with them, in ${unit} (${changeText(a.reference, a.model)} error).`,
    );
    add(
      `Both use Ridge with the same fashion inputs and ${a.n} completed test months, ${a.start}–${a.end}${historical ? ", using only outcomes recorded by your selected date" : ""}. This evaluates historical performance, rather than just the prediction currently shown. The selected forecast can use a different model family.`,
    );
    return out;
  }
  if (
    /correlat|relationship|associat|move.*together|which.*indicator|compar.*(?:employment|inflation|risk)/i.test(
      q,
    ) &&
    !/caus|\bevent\b/i.test(q)
  ) {
    let rows = correlationsThrough(data, d.id, cutoff);
    const terms = [
      ["unemployment", /employment/],
      ["inflation", /inflation/],
      ["geopolitical", /geopolit/],
      ["trade", /trade/],
      ["policy", /policy|uncertainty/],
    ];
    const keys = terms.filter(([, r]) => r.test(q)).map(([k]) => k);
    if (keys.length)
      rows = rows.filter((r) => keys.some((k) => r.indicator.includes(k)));
    if (!rows.length) {
      add(
        `No varying, overlapping indicator observations are available for this selection through ${month(cutoff)}.`,
      );
      return out;
    }
    const adjusted = rows.filter((r) => r.adjusted !== null),
      ranked = (adjusted.length ? adjusted : rows).sort(
        (a, b) => Math.abs(b.adjusted ?? b.raw) - Math.abs(a.adjusted ?? a.raw),
      ),
      lead = ranked[0];
    add(
      `Through ${month(cutoff)}, the largest measured association for ${d.category} is with ${lead.name}: ${adjusted.length ? "seasonally adjusted monthly-change correlation" : "raw monthly correlation"} r = ${fmt(lead.adjusted ?? lead.raw)}. The measurements tended to move in ${(lead.adjusted ?? lead.raw) >= 0 ? "the same" : "opposite"} directions.`,
    );
    add(
      `Compared ${ranked.length} available indicator${ranked.length === 1 ? "" : "s"}. For ${lead.name}, the overlap is ${lead.start}–${lead.end}, ${lead.n} monthly observations. The raw correlation is ${fmt(lead.raw)}. ${adjusted.length ? "The ranking removes recurring seasonal patterns from monthly changes." : "Adjusted comparisons need at least 48 consecutive-month changes."} This is a descriptive ranking; it does not test forecast accuracy.`,
    );
    for (const r of ranked.slice(1, 3))
      add(
        `${r.name}: r = ${fmt(r.adjusted ?? r.raw)} (${r.start}–${r.end}).`,
        true,
      );
    add(
      "Historical cutoffs recalculate descriptive correlations from the displayed data. These rankings do not inherit the full-study significance tests.",
      true,
    );
    return out;
  }
  if (/reliab|trust|accur|error|baseline|simple|confidence/i.test(q)) {
    const a = matchedErrors(
      data,
      d.id,
      h,
      method,
      selection.reference_baseline,
      cutoff,
    );
    if (!a) {
      add(
        `There are no completed test predictions for this model through ${month(cutoff)}. A forecast is available, but its accuracy cannot yet be assessed from completed tests at that date.`,
      );
      return out;
    }
    add(
      `${d.category}: the selected model had ${a.model < a.reference ? "lower" : a.model > a.reference ? "higher" : "the same"} average error than a simple forecast that reuses ${referenceDescription(selection.reference_baseline)}. Model: ${fmt(a.model)} ${unit}; simple forecast: ${fmt(a.reference)} ${unit}, over ${a.n} completed ${h}-month tests (${a.start}–${a.end}).`,
    );
    add(
      `These figures summarize completed tests through ${month(cutoff)}. They describe typical historical error, rather than a guaranteed range for the selected prediction.`,
    );
    return out;
  }
  if (/caus|\bevents?\b|election|conflict/i.test(q)) {
    add(
      "The saved data contain economic and geopolitical indicator histories, but no event-attribution analysis. They cannot identify a specific event that caused a fashion change. Ask which indicators moved with this style to compare the available measurements.",
    );
    return out;
  }
  if (/data|source|evidence|measure|index|percent|support/i.test(q)) {
    add(
      `${d.category} uses ${c.audit.collection}, ${c.audit.first_month.slice(0, 7)}–${month(cutoff)}. ${d.measurement === "search" ? "The measurement is relative search interest on a 0–100 index from Google Trends." : "The measurement is the percentage of available clothing-photo labels assigned to this feature, pooled across StreetStyle-27K and GeoStyle."}`,
    );
    add(
      `Available world indicators: ${Object.values(c.audit.context_names || {}).join(", ")}. Forecasts use earlier indicator values and changes with a two-month lag. The saved observations and predictions are linked below.`,
    );
    return out;
  }
  if (
    /world context|economic|geopolit|indicator|unemployment|inflation/i.test(
      q,
    ) &&
    !/forecast|predict|outlook/i.test(q)
  ) {
    add(
      `World context for ${d.category} means ${Object.values(c.audit.context_names || {}).join(", ")}. The forecast uses earlier observations and changes, lagged by two months. The comparison graph plots fashion and indicator history on separate rescaled lines.`,
    );
    add(
      "Ask which indicator has the strongest correlation to compare co-movement, or whether world context improves accuracy to compare prediction errors.",
    );
    return out;
  }
  if (
    /since|history|historical|changed|trend.*(?:in|from)|\b(?:19|20)\d{2}\b/i.test(
      q,
    ) &&
    !/forecast|predict|outlook|why/i.test(q)
  ) {
    const year = q.match(/\b(?:19|20)\d{2}\b/)?.[0],
      observed = data.observations
        .filter(
          (r) =>
            r.style_id === d.id &&
            month(r.month) <= month(cutoff) &&
            (!year ||
              (/since|from/.test(q)
                ? r.month.slice(0, 4) >= year
                : r.month.startsWith(year))),
        )
        .sort((a, b) => a.month.localeCompare(b.month));
    if (!observed.length) {
      add(
        `There are no observations for that period through ${month(cutoff)}.`,
      );
      return out;
    }
    const first = observed[0],
      last = observed.at(-1),
      change = last.share_pct - first.share_pct;
    add(
      `${d.category} went from ${fmt(first.share_pct)} in ${month(first.month)} to ${fmt(last.share_pct)} in ${month(last.month)}, a ${change >= 0 ? "rise" : "fall"} of ${fmt(Math.abs(change))} ${unit} across ${observed.length} monthly observations.`,
    );
    return out;
  }
  if (
    /forecast|outlook|predict|project|ris|fall|change|why/i.test(q) &&
    forecast
  ) {
    const delta = forecast.prediction - forecast.current;
    add(
      `${d.category}: from ${month(forecast.origin)}, the ${h}-month forecast for ${month(forecast.target)} is ${forecast.prediction.toFixed(1)}${d.measurement === "search" ? " index points" : "%"}, compared with ${forecast.current.toFixed(1)} at the selected date. That is a predicted ${delta >= 0 ? "increase" : "decrease"} of ${fmt(Math.abs(delta))} ${unit}.`,
    );
    if (context.revealed && Number.isFinite(forecast.actual))
      add(
        `The recorded outcome was ${forecast.actual.toFixed(1)}${d.measurement === "search" ? " index points" : "%"}. Absolute forecast error: ${fmt(Math.abs(forecast.prediction - forecast.actual))} ${unit}.`,
      );
    if (/why/i.test(q))
      add(
        "The model learns from earlier values and seasonal patterns. The saved results do not include a feature-attribution analysis explaining this individual prediction.",
      );
    return out;
  }
  if (historical) {
    add(
      `I don’t have a supported answer to that question for ${d.category} through ${month(cutoff)}. You can ask about forecast accuracy, indicator correlations, the recorded history, or the data sources.`,
    );
    return out;
  }
  return null;
}

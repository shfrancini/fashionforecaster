// AI-assisted implementation; see ATTRIBUTION.md.
import { plot } from "./interactive-chart.mjs";
import { browseGroups } from "./browse-groups.mjs";
import { availableForecasts, historyThrough } from "./forecast-date.mjs";
import { displayText, displayData } from "./display.mjs";
import {
  rankedRelationships,
  relationshipText,
  number as relationshipNumber,
} from "./relationships.mjs";
import {
  assessmentFor,
  changeText,
  errorNumber,
  referenceDescription,
} from "./product-core.mjs";
// Source-aware forecasts in one interface.
const $ = (s) => document.querySelector(s),
  fmt = (n) => (Number.isFinite(n) ? n.toFixed(1) : "—");
const names = {
  fashion_directions: "Fashion directions",
  hemlines: "Hemlines",
  apparel_search: "Clothing searches",
  denim: "Denim",
  clothing_pattern: "Patterns",
  major_color: "Colors",
  wearing_necktie: "Neckties",
  collar_presence: "Collars",
  wearing_scarf: "Scarves",
  sleeve_length: "Sleeves",
  neckline_shape: "Necklines",
  clothing_category: "Garments",
  wearing_jacket: "Jackets",
  wearing_hat: "Hats",
  wearing_glasses: "Glasses",
  multiple_layers: "Layering",
};
const presenceLabels = {
  wearing_hat: ["Without a hat", "With a hat"],
  wearing_necktie: ["Without a tie", "With a tie"],
  collar_presence: ["Without a collar", "With a collar"],
  wearing_scarf: ["Without a scarf", "With a scarf"],
  wearing_jacket: ["Without a jacket", "With a jacket"],
  wearing_glasses: ["Without glasses", "With glasses"],
  multiple_layers: ["Single layer", "Multiple layers"],
};
function styleName(d) {
  const labels = presenceLabels[d.attribute];
  return labels && /^(no|yes)$/i.test(d.category)
    ? labels[d.category.toLowerCase() === "yes" ? 1 : 0]
    : d.category;
}
const dateLabel = (v) =>
  new Date(v.slice(0, 10) + "T00:00:00Z").toLocaleDateString("en-US", {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
function rescale(a) {
  const v = a.filter(Number.isFinite),
    lo = Math.min(...v),
    hi = Math.max(...v);
  return a.map((n) =>
    Number.isFinite(n) ? (hi === lo ? 50 : (100 * (n - lo)) / (hi - lo)) : null,
  );
}
function corr(a, b) {
  const p = a.map((v, i) => [v, b[i]]).filter((r) => r.every(Number.isFinite));
  if (p.length < 3) return null;
  const ma = p.reduce((s, r) => s + r[0], 0) / p.length,
    mb = p.reduce((s, r) => s + r[1], 0) / p.length;
  let n = 0,
    x = 0,
    y = 0;
  for (const [a, b] of p) {
    n += (a - ma) * (b - mb);
    x += (a - ma) ** 2;
    y += (b - mb) ** 2;
  }
  return x && y ? n / Math.sqrt(x * y) : null;
}
try {
  const response = await fetch("data/unified-styles.json");
  if (!response.ok) throw Error("The integrated data could not be loaded.");
  const data = displayData(await response.json()),
    defs = data.audit.definitions;
  const assessmentResponse = await fetch("data/forecast-assessments.json");
  if (!assessmentResponse.ok)
    throw Error("Forecast assessments could not be loaded.");
  const assessments = await assessmentResponse.json();
  const relationshipResponse = await fetch("data/relationship-evidence.json");
  if (!relationshipResponse.ok)
    throw Error(
      "Relationship analysis could not be loaded. Run src/relationship_evidence.py.",
    );
  const relationships = await relationshipResponse.json();
  if (relationships.payload_sha256 !== assessments.payload_sha256)
    throw Error("Relationship evidence is stale. Rebuild the analysis.");

  $("#attribute").add(new Option("All styles – overview", "all"));
  for (const [key, label] of Object.entries(names))
    if (defs.some((d) => d.attribute === key))
      $("#attribute").add(new Option(label, key));
  $("#approach").replaceChildren(
    new Option("Style history only", "history"),
    new Option("Style history + other styles", "cross_source"),
    new Option("Styles + world context", "context"),
  );
  $("#approach").value = "context";
  $("#chart-mode").add(new Option("Full measured history", "history"));
  $("#attribute").value = "all";
  window.fashionChatEvidence = {
    data,
    assessments,
    relationships,
    chooseStyle(id) {
      const d = defs.find((d) => d.id === id);
      if (!d) return;
      $("#attribute").value = d.attribute;
      updateValues();
      $("#value").value = id;
      render(true);
      window.dispatchEvent(new Event("fashion-selection-change"));
    },
  };
  let forecastKey = "",
    revealed = false;
  const index = new Map();
  for (const r of data.observations) {
    if (!index.has(r.style_id)) index.set(r.style_id, []);
    index.get(r.style_id).push(r);
  }
  for (const rows of index.values())
    rows.sort((a, b) => a.month.localeCompare(b.month));
  const predIndex = new Map();
  for (const r of data.predictions) {
    if (!predIndex.has(r.style_id)) predIndex.set(r.style_id, []);
    predIndex.get(r.style_id).push(r);
  }
  function updateValues() {
    if ($("#attribute").value === "all") {
      $("#value").replaceChildren(new Option("All available styles", "all"));
      $("#value").disabled = true;
      render();
      return;
    }
    $("#value").disabled = false;
    const options = defs.filter((d) => d.attribute === $("#attribute").value);
    $("#value").replaceChildren();
    for (const d of options)
      $("#value").add(new Option(styleName(d) + "", d.id));
    render(true);
  }
  function renderRelationships() {
    const world =
        document.body.dataset.page === "outlook" &&
        $("#approach").value === "context",
      all = $("#attribute").value === "all";
    const historical =
      $("#attribute").value !== "all" &&
      $("#forecast-from").value &&
      $("#forecast-from").value !== $("#forecast-from").options[0]?.value;
    $("#model-controls").hidden = !world;
    $("#relationship-explorer").hidden = !world || historical;
    if (!world || historical) return;
    const selected = all ? null : $("#value").value,
      pool = relationships.records.filter(
        (r) => !selected || r.style_id === selected,
      ),
      ranked = rankedRelationships(relationships, selected),
      passing = ranked.filter((r) => r.passes_screen);
    $("#relationship-scope").textContent = all
      ? "Across all eligible styles and indicators"
      : "For " + styleName(defs.find((d) => d.id === selected));
    $("#relationship-verdict").textContent = ranked.length
      ? passing.length +
        " of " +
        ranked.length +
        " eligible pairs pass the exploratory screen. " +
        (passing.length
          ? "Inspect their size, consistency and forecast accuracy separately."
          : "No pair in this selection passes all checks. The largest associations below are leads to investigate, not established effects.")
      : "This source has fewer than 48 monthly changes or insufficient variation. Raw comparisons remain available below; adjusted ranking is unavailable.";
    $("#relationship-ranking").replaceChildren();
    for (const r of (ranked.length ? ranked : pool).slice(0, 3)) {
      const tr = document.createElement("tr");
      for (const value of [
        r.attribute.replaceAll("_", " ") +
          " / " +
          r.style +
          " · " +
          displayText(r.collection),
        r.indicator_name,
        relationshipNumber(r.adjusted_r),
        r.adjusted_r === null
          ? "Not enough history"
          : r.stable
            ? "Same direction"
            : "Direction changed",
      ]) {
        const td = document.createElement("td");
        td.textContent = value;
        tr.append(td);
      }
      const td = document.createElement("td"),
        button = document.createElement("button");
      button.type = "button";
      button.textContent = "Inspect";
      button.setAttribute(
        "aria-label",
        "Inspect " + r.style + " and " + r.indicator_name,
      );
      button.onclick = () => {
        const d = defs.find((d) => d.id === r.style_id);
        $("#attribute").value = d.attribute;
        updateValues();
        $("#value").value = d.id;
        render(true);
        $("#world-signal").value = r.indicator;
        render();
        $("#world-title").scrollIntoView({
          behavior: "smooth",
          block: "start",
        });
      };
      td.append(button);
      tr.append(td);
      $("#relationship-ranking").append(tr);
    }
    $("#relationship-method").textContent =
      relationships.method + " " + relationships.limitations;
  }
  function overview() {
    renderRelationships();
    const all = $("#attribute").value === "all",
      key = document.body.dataset.page || "start",
      about = key === "about" || key === "method";
    const active = key === "outlook",
      relationshipMode = active && $("#approach").value === "context";
    $("#forecast-mode-status").textContent =
      $("#approach").value === "context"
        ? "World context is included in the forecast. Indicator comparisons appear below."
        : $("#approach").value === "cross_source"
          ? "Forecast uses this style and other styles."
          : "Forecast uses this style’s history.";
    $("#analysis").hidden = !active;
    $("#start").hidden = key !== "start";
    $("#about").hidden = key !== "about";
    $("#forecast-from-control").hidden = all;
    $("#all-styles-overview").hidden = !active || !all;
    $("#outlook").hidden = !active || all;
    $("#methods").hidden = !active || all;
    $("#world").hidden = !(relationshipMode && !all);
    if (!all) return;
    window.fashionForecastSnapshot = null;

    const h = Number($("#horizon").value),
      approach = $("#approach").value;
    $("#selection-summary").textContent =
      "Selected: All " +
      defs.length +
      " signals · " +
      h +
      " month" +
      (h === 1 ? "" : "s") +
      " ahead · " +
      $("#approach").selectedOptions[0].textContent;
    $("#context-details").textContent =
      "Forecast models use economic and geopolitical observations and their changes lagged by two months. Available indicators vary by source. The relationship view compares observed history, not forecasts or causal effects. Macro data are revised; these are retrospective experiments.";
    $("#data-coverage").textContent =
      "11 search histories · 46 combined clothing-photo measurements · dates vary by source";
    $("#broad-status").textContent = "";
    const world = ["world", "context"].includes(key),
      models = false,
      chat = key === "chat";
    $("#chat-selection").textContent =
      "All styles · answers keep each source and measurement separate";
    window.dispatchEvent(new Event("fashion-selection-change"));
    $("#baseline-overview").hidden = false;
    if (true) {
      const table = document.createElement("table"),
        caption = document.createElement("caption");
      caption.textContent = "Did the selected models beat a simple forecast?";
      table.append(caption);
      const head = document.createElement("thead"),
        tr = document.createElement("tr");
      for (const text of [
        "Evaluation group",
        "Styles with lower test error",
        "Simple forecast",
      ]) {
        const th = document.createElement("th");
        th.textContent = text;
        tr.append(th);
      }
      head.append(tr);
      table.append(head);
      const body = document.createElement("tbody");
      for (const [id, c] of Object.entries(data.cohorts)) {
        const rows = defs
            .filter((d) => d.cohort === id)
            .map((d) => assessmentFor(data, assessments, d.id, h, approach)),
          row = document.createElement("tr");
        for (const text of [
          c.audit.collection,
          rows.filter((a) => a.beats_reference).length + " of " + rows.length,
          "Reuse " +
            referenceDescription(c.selections[String(h)].reference_baseline),
        ]) {
          const td = document.createElement("td");
          td.textContent = text;
          row.append(td);
        }
        body.append(row);
      }
      table.append(body);
      $("#baseline-overview").replaceChildren(table);
    }
    $("#overview-help").textContent = chat
      ? "Choose a style below to start a focused conversation. All styles is a browsing overview; the assistant needs a specific style for its answers."
      : world
        ? "Inspect a relationship above, or browse a source below to compare its history. Each relationship retains its own source, dates and measurement."
        : "Browse search interest or clothing in photographs. Choose a style to see its history, forecast, accuracy, and chat explanations.";
    const existing = new Map(
      [...$("#overview-groups").children]
        .filter((e) => e.open)
        .map((e) => [e.dataset.cohort, true]),
    );
    $("#overview-groups").replaceChildren();
    for (const { id: cohortId, label, definitions: group } of browseGroups(
      defs,
    )) {
      const details = document.createElement("details");
      details.className = "overview-source";
      details.dataset.cohort = cohortId;
      details.open = existing.has(cohortId);
      const summary = document.createElement("summary");
      summary.textContent =
        label +
        " · " +
        group.length +
        (group.length === 1 ? " style" : " styles");
      details.append(summary);
      const note = document.createElement("p");
      note.className = "table-note";
      const search = group[0].measurement === "search";
      note.textContent = search
        ? "Google Trends · Each search has its own 0–100 index and date range. Search coverage varies by category."
        : "StreetStyle-27K + GeoStyle · Share of labeled clothing records (%).";
      details.append(note);
      const wrap = document.createElement("div");
      wrap.className = "table-scroll";
      const table = document.createElement("table"),
        head = document.createElement("thead"),
        tr = document.createElement("tr");
      for (const label of world || chat
        ? ["Style", "Latest observed", "Explore"]
        : models
          ? [
              "Style",
              "Model error",
              "Simple comparison error",
              "Past result",
              "Explore",
            ]
          : [
              "Style",
              "Data through",
              "Latest observed",
              "Forecast",
              "Forecast month",
              "Past accuracy",
              "Explore",
            ]) {
        const th = document.createElement("th");
        th.textContent = label;
        tr.append(th);
      }
      head.append(tr);
      table.append(head);
      const body = document.createElement("tbody");
      for (const d of group) {
        const a = assessmentFor(data, assessments, d.id, h, approach),
          row = document.createElement("tr"),
          value = (n) => fmt(n) + (search ? " index" : "%");
        const cells =
          world || chat
            ? [styleName(d), value(a.current)]
            : models
              ? [
                  styleName(d),
                  fmt(a.test_MAE) + " " + a.unit,
                  fmt(a.baseline_MAE) + " " + a.unit,
                  a.beats_reference
                    ? "Lower error than comparison"
                    : "Did not beat comparison",
                ]
              : [
                  styleName(d),
                  dateLabel(data.cohorts[d.cohort].audit.last_month),
                  value(a.current),
                  value(a.prediction),
                  dateLabel(a.target + "-01"),
                  a.beats_reference
                    ? "Beat simple reference"
                    : "Did not beat reference",
                ];
        for (const text of cells) {
          const td = document.createElement("td");
          td.textContent = text;
          row.append(td);
        }
        const cell = document.createElement("td"),
          button = document.createElement("button");
        button.type = "button";
        button.textContent = "View style";
        button.setAttribute(
          "aria-label",
          "View " + styleName(d) + " · " + d.location,
        );
        button.onclick = () => {
          $("#attribute").value = d.attribute;
          updateValues();
          $("#value").value = d.id;
          render(true);
          window.dispatchEvent(new Event("fashion-data-ready"));
        };
        cell.append(button);
        row.append(cell);
        body.append(row);
      }
      table.append(body);
      wrap.append(table);
      details.append(wrap);
      $("#overview-groups").append(details);
    }
  }
  window.addEventListener("fashion-page-change", () => render());
  function render(resetContext = false) {
    if ($("#attribute").value === "all") {
      overview();
      return;
    }
    overview();
    const id = $("#value").value,
      d = defs.find((d) => d.id === id),
      cohort = data.cohorts[d.cohort],
      audit = cohort.audit,
      search = d.measurement === "search",
      h = Number($("#horizon").value),
      selection = cohort.selections[String(h)],
      method = selection["primary_" + $("#approach").value],
      baseline = selection.reference_baseline,
      unit = search ? "index pts" : "pp";
    const pred = predIndex.get(id),
      allObserved = index.get(id),
      test = pred.filter(
        (r) => r.horizon === h && r.method === method && r.block === "test",
      );
    const choices = availableForecasts(
      pred,
      h,
      method,
      cohort.evaluation.validation_targets.split("–")[1],
    );
    const key = id + "|" + h + "|" + method,
      previous = $("#forecast-from").value;
    if (key !== forecastKey) {
      $("#forecast-from").replaceChildren(
        ...choices.map(
          (r) =>
            new Option(
              dateLabel(r.origin) +
                (r.block === "future" ? " · latest data" : ""),
              r.origin,
            ),
        ),
      );
      if (choices.some((r) => r.origin === previous))
        $("#forecast-from").value = previous;
      forecastKey = key;
      revealed = false;
    }
    const future =
        choices.find((r) => r.origin === $("#forecast-from").value) ||
        choices[0],
      historical = future.block === "test";
    const observed = historyThrough(
        allObserved,
        future.origin,
        future.target,
        revealed,
      ),
      last = allObserved.find(
        (r) => r.month.slice(0, 10) === future.origin.slice(0, 10),
      );
    renderRelationships();
    $("#chart-mode").disabled = historical;
    if (historical) $("#chart-mode").value = "future";
    $("#methods").hidden = false;
    $("#new-error").closest("article").hidden = historical;
    $("#forecast-reveal").hidden = !historical;
    $("#reveal-outcome").textContent = revealed
      ? "Hide actual result"
      : "Reveal actual result";
    $("#reveal-outcome").setAttribute("aria-pressed", String(revealed));
    $("#forecast-outcome").textContent =
      historical && revealed
        ? "Actual for " +
          dateLabel(future.target) +
          ": " +
          fmt(future.actual) +
          (search ? " index" : "%") +
          " · Forecast error: " +
          fmt(Math.abs(future.prediction - future.actual)) +
          " " +
          unit
        : "";
    window.fashionForecastSnapshot = historical
      ? {
          style: styleName(d),
          origin: dateLabel(future.origin),
          target: dateLabel(future.target),
          current: future.current,
          prediction: future.prediction,
          actual: revealed ? future.actual : null,
          unit: search ? "index" : "%",
          revealed,
        }
      : null;
    const assessment = assessmentFor(
      data,
      assessments,
      id,
      h,
      $("#approach").value,
    );
    const contextNames = audit.context_names || {
      geopolitical_risk: "Global geopolitical risk",
      global_policy_uncertainty: "Global economic policy uncertainty",
      spain_unemployment: "Spain unemployment",
    };
    if (
      resetContext ||
      !Object.hasOwn(contextNames, $("#world-signal").value)
    ) {
      $("#world-signal").replaceChildren();
      for (const [k, v] of Object.entries(contextNames))
        $("#world-signal").add(new Option(v, k));
    }
    $("#data-coverage").textContent =
      dateLabel(audit.first_month) +
      "–" +
      dateLabel(audit.last_month) +
      " · " +
      (search ? "Search interest" : "Clothing in photographs") +
      " · " +
      d.location;
    $("#broad-status").textContent = "";
    $("#selection-summary").textContent =
      "Selected: " +
      styleName(d) +
      " · " +
      "From " +
      dateLabel(future.origin) +
      " · " +
      h +
      (h === 1 ? " month ahead" : " months ahead") +
      " · " +
      $("#approach").selectedOptions[0].textContent;
    const reliability = assessment.beats_reference
      ? "The model was more accurate."
      : assessment.test_MAE === assessment.baseline_MAE
        ? "Both had the same average error."
        : "The simple forecast was more accurate.";
    const referenceRule =
      baseline === "seasonal_naive"
        ? "reusing the value from the same month a year earlier"
        : baseline === "last_observation"
          ? "keeping the last measured value unchanged"
          : "using a simple historical rule";
    $("#forecast-takeaway").textContent = historical
      ? "Prediction: " +
        fmt(future.prediction) +
        (search ? " index" : "%") +
        " for " +
        dateLabel(future.target) +
        ". " +
        (revealed
          ? "The actual result is now shown alongside the prediction."
          : "Reveal the actual result to check the prediction.")
      : (assessment.beats_reference
          ? "In past tests, this model was more accurate than "
          : "In past tests, this model was less accurate than ") +
        referenceRule +
        ". Predicting " +
        dateLabel(future.target) +
        ".";
    $("#model-takeaway").textContent =
      styleName(d) +
      " · Historical accuracy: " +
      reliability +
      " Average error: " +
      errorNumber(assessment.test_MAE) +
      " " +
      assessment.unit +
      " for the selected model; " +
      errorNumber(assessment.baseline_MAE) +
      " for a simple forecast that reuses " +
      referenceDescription(baseline) +
      ". Compared over the same " +
      assessment.test_months +
      " test months.";
    $("#last-share-label").textContent =
      "LAST OBSERVED · " + dateLabel(future.origin).toUpperCase();
    $("#last-share").textContent = fmt(last.share_pct) + (search ? "" : "%");
    $("#measurement-note").textContent = search
      ? "Relative search interest on a 0–100 scale within the source export; not a percentage of people or absolute search counts."
      : "Share of labeled outfits in this photo sample, not the general population.";
    $("#new-forecast").textContent =
      fmt(future.prediction) + (search ? "" : "%");
    $("#forecast-label").textContent =
      "PREDICTED · " + dateLabel(future.target).toUpperCase();
    $("#new-error").textContent =
      errorNumber(
        test.reduce((s, r) => s + Math.abs(r.prediction - r.actual), 0) /
          test.length,
      ) +
      " " +
      (search ? "index points" : "percentage points");
    $("#test-period").textContent =
      "Average distance from actual values in " +
      test.length +
      " past test months (" +
      cohort.evaluation.test_targets +
      ").";
    $("#quality-note").textContent = search
      ? `Source quality: ${fmt(100 * d.zero_fraction)}% zero values; ${fmt(100 * d.censored_fraction)}% reported below 1 and represented as 0.5. Low-volume series can be unreliable. Final export months are excluded conservatively. Independently normalized exports cannot rank absolute popularity.`
      : "This collection reflects sampled photographs and inherited attribute labels. Geography, photo selection and annotation errors limit representativeness.";
    const label =
      styleName(d) + " · " + (search ? "search interest" : d.location);
    $("#style-title").textContent = label;
    $("#chat-selection").textContent =
      label +
      " · " +
      h +
      (h === 1 ? " month · " : " months · ") +
      $("#approach").selectedOptions[0].textContent;
    window.dispatchEvent(new Event("fashion-selection-change"));
    const actual = new Map(observed.map((r) => [r.month, r.share_pct]));
    let months = observed.map((r) => r.month),
      ml = new Map(),
      base = new Map();
    if (historical || $("#chart-mode").value === "future") {
      months = months.filter((m) => m <= future.origin.slice(0, 10)).slice(-36);
      const end = future.target.slice(0, 10),
        cursor = new Date(last.month + "T00:00:00Z");
      while (cursor.toISOString().slice(0, 10) < end) {
        cursor.setUTCMonth(cursor.getUTCMonth() + 1);
        months.push(cursor.toISOString().slice(0, 10));
      }
      ml.set(last.month, last.share_pct);
      ml.set(end, future.prediction);
      const b = pred.find(
        (r) =>
          r.horizon === h &&
          r.method === baseline &&
          r.origin === future.origin,
      );
      base.set(last.month, last.share_pct);
      base.set(end, b.prediction);
    } else if ($("#chart-mode").value === "test") {
      months = months.filter((m) => m >= test[0].target.slice(0, 10));
      for (const r of test) ml.set(r.target.slice(0, 10), r.prediction);
      for (const r of pred.filter(
        (r) => r.horizon === h && r.method === baseline && r.block === "test",
      ))
        base.set(r.target.slice(0, 10), r.prediction);
    }
    plot(
      $("#style-chart"),
      months,
      [
        { values: actual, color: "#182338" },
        { values: ml, color: "#78899e", dash: "6 4", connect: true },
        { values: base, color: "#a0aab7", dash: "2 4", connect: true },
      ],
      label + " measurements and forecasts",
    );
    $("#measured-legend").textContent =
      "— " + (search ? "Measured search index" : "Measured outfit share");
    for (const e of document.querySelectorAll("[data-measure-unit]"))
      e.textContent = search ? "index" : "%";
    $("#style-values").replaceChildren();
    for (const m of months) {
      const tr = document.createElement("tr");
      for (const v of [
        m.slice(0, 7),
        fmt(actual.get(m)),
        fmt(ml.get(m)),
        fmt(base.get(m)),
      ]) {
        const td = document.createElement("td");
        td.textContent = v;
        tr.append(td);
      }
      $("#style-values").append(tr);
    }
    $("#export-style").onclick = () => {
      const rows = historical
          ? [{ ...future, actual: revealed ? future.actual : null }]
          : pred.filter((r) => r.horizon === h && r.method === method),
        headers = [
          "style_id",
          "origin",
          "target",
          "horizon",
          "method",
          "block",
          "current",
          "actual",
          "prediction",
        ];
      const csv = [
        headers.join(","),
        ...rows.map((r) =>
          headers.map((k) => JSON.stringify(r[k] ?? "")).join(","),
        ),
      ].join("\n");
      const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" })),
        a = document.createElement("a");
      a.href = url;
      a.download = "fashion-context-" + id.replaceAll(":", "-") + ".csv";
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    };
    const signal = $("#world-signal").value,
      macro = new Map(
        cohort.macro.map((r) => [r.month.slice(0, 10), r[signal]]),
      ),
      wm = historyThrough(allObserved, future.origin, future.target, false).map(
        (r) => r.month,
      ),
      a = wm.map((m) => actual.get(m)),
      b = wm.map((m) => macro.get(m)),
      ra = rescale(a),
      rb = rescale(b);
    plot(
      $("#world-chart"),
      wm,
      [
        { values: new Map(wm.map((m, i) => [m, ra[i]])), color: "#182338" },
        {
          values: new Map(wm.map((m, i) => [m, rb[i]])),
          color: "#78899e",
          dash: "6 4",
        },
      ],
      label + " and world context, independently rescaled",
    );
    $("#world-title").textContent = styleName(d) + " & " + contextNames[signal];
    $("#world-style-legend").textContent = "— " + styleName(d);
    $("#world-context-legend").textContent = "┄ " + contextNames[signal];
    const relationship = relationships.records.find(
      (r) => r.style_id === id && r.indicator === signal,
    );
    $("#relationship").textContent = historical
      ? "Correlation through " +
        dateLabel(future.origin) +
        ": " +
        fmt(
          corr(
            a.filter((_, i) => wm[i] <= future.origin.slice(0, 10)),
            b.filter((_, i) => wm[i] <= future.origin.slice(0, 10)),
          ),
        ) +
        "."
      : displayText(relationshipText(relationship));
    const metrics = cohort.metrics.filter(
      (r) => r.horizon === h && r.block === "test",
    );
    $("#new-models").replaceChildren();
    for (const r of metrics) {
      const tr = document.createElement("tr");
      for (const v of [
        r.method,
        errorNumber(r.MAE),
        errorNumber(r.RMSE),
        fmt(100 * r.direction_accuracy) + "%",
      ]) {
        const td = document.createElement("td");
        td.textContent = v;
        tr.append(td);
      }
      $("#new-models").append(tr);
    }
    $("#metric-unit").textContent = unit;
    $("#rmse-unit").textContent = unit;
    $("#evaluation-summary").textContent =
      "Test period: " +
      cohort.evaluation.test_targets +
      ". The detailed table compares all styles in " +
      audit.collection.toLowerCase() +
      ". The summary below is for " +
      styleName(d) +
      " only.";
    const scores = Object.fromEntries(metrics.map((r) => [r.method, r.MAE]));
    $("#experiment-verdict").textContent =
      "Cohort-level matched Ridge comparison: shared fashion evidence changes test MAE from " +
      errorNumber(scores["ridge:history"]) +
      " to " +
      errorNumber(scores["ridge:cross_source"]) +
      " " +
      unit +
      " (" +
      changeText(scores["ridge:history"], scores["ridge:cross_source"]) +
      "). Adding economic/geopolitical inputs changes it to " +
      errorNumber(scores["ridge:context"]) +
      " " +
      unit +
      " (" +
      changeText(scores["ridge:cross_source"], scores["ridge:context"]) +
      "). Models are selected using validation, not this test.";
    $("#world-accuracy").textContent =
      "Does world context help? Across " +
      audit.collection +
      ", average error was " +
      errorNumber(scores["ridge:cross_source"]) +
      " " +
      assessment.unit +
      " without world indicators and " +
      errorNumber(scores["ridge:context"]) +
      " with them (" +
      changeText(scores["ridge:cross_source"], scores["ridge:context"]) +
      " error). Both use the same Ridge model type and test dates. This is a dataset-wide comparison, separate from the selected style’s result above.";
    $("#sample-summary").textContent =
      audit.n_months +
      " months in this cohort. Related fashion measures and repeated months are not independent examples. Errors are not averaged across unlike source measurements.";
    $("#integration-details").textContent =
      "This style’s past values use earlier values of this signal. Other styles add the other catalog signals from two months earlier, with availability flags. World context adds lagged economic and geopolitical values and changes. Training uses only labels observed by each prediction origin. Missing source periods remain missing. Sources with shorter coverage contribute only when available.";
    $("#coverage-details").textContent =
      "One catalog: 11 search histories and 46 clothing features from combined research-photo records. Photo percentages use summed positive and available-label counts each month. The mixture of source records changes over time; this is not a national sample.";
    $("#context-details").textContent =
      "For the selected signal: " +
      Object.values(contextNames).join(", ") +
      ". Observation values and three-month changes are lagged two months. Macro values are revised; historical Trends exports use full-window normalization. These are retrospective experiments, not verified real-time simulations or causal models.";
    $("#active-source").href =
      audit.original_research ||
      audit.source ||
      "https://geostyle.cs.cornell.edu/";
    $("#active-source").textContent = "Selected measurement’s source/research";
    $("#model-source").href = $("#active-source").href;
    $("#supporting-evidence").replaceChildren();
    if (d.measurement === "outfit") {
      const note = document.createElement("p");
      note.className = "table-note";
      note.textContent =
        "Combined clothing-photo data: counts are added across matching labels before calculating each monthly percentage. Source availability changes over time, so this describes the pooled research sample, not national adoption.";
      $("#supporting-evidence").append(note);
    }
  }
  $("#forecast-from").addEventListener("change", () => {
    revealed = false;
    render();
  });
  $("#reveal-outcome").addEventListener("click", () => {
    revealed = !revealed;
    render();
  });
  $("#chart-mode").addEventListener("change", () => {
    if (window.fashionForecastSnapshot) $("#chart-mode").value = "future";
  });
  $("#coverage-table").replaceChildren();
  for (const c of Object.values(data.cohorts)) {
    const a = c.audit,
      tr = document.createElement("tr");
    for (const v of [
      a.collection,
      a.definitions.length,
      a.n_months,
      dateLabel(a.first_month) + "–" + dateLabel(a.last_month),
      a.n_person_instances === null
        ? "Search index"
        : a.n_person_instances.toLocaleString() + " outfit records",
    ]) {
      const td = document.createElement("td");
      td.textContent = v;
      tr.append(td);
    }
    $("#coverage-table").append(tr);
  }
  window.addEventListener("fashion-chat-context", (event) => {
    const context = event.detail,
      chosen = defs.find((d) => d.id === context.style_ids?.[0]);
    if (chosen) {
      $("#attribute").value = chosen.attribute;
      updateValues();
      $("#value").value = chosen.id;
    }
    $("#horizon").value = String(context.horizon);
    $("#approach").value = context.approach;
    render(true);
    if (context.style_ids?.length > 1)
      $("#chat-selection").textContent =
        "Comparing " +
        context.style_ids
          .map((id) => defs.find((d) => d.id === id)?.category || id)
          .join(" and ") +
        " · " +
        context.horizon +
        " months. Other pages show the first style.";
  });
  $("#color-demo").addEventListener("click", () => {
    const d =
      defs.find((d) => d.attribute === "major_color" && d.category === "Red") ||
      defs.find((d) => d.attribute === "major_color");
    window.fashionChatEvidence.chooseStyle(d.id);
    location.hash = "outlook";
  });
  $("#start-demo").addEventListener("click", () => {
    const d = defs.find((d) => d.cohort === "us_denim");
    window.fashionChatEvidence.chooseStyle(d.id);
    location.hash = "outlook";
  });
  $("#attribute").addEventListener("change", updateValues);
  $("#value").addEventListener("change", () => render(true));
  for (const id of ["horizon", "approach", "chart-mode", "world-signal"])
    $("#" + id).addEventListener("change", () => render());
  $("#approach").addEventListener("input", () => render());
  $("#attribute").value = "fashion_directions";
  updateValues();
  $("#attribute").value = "all";
  updateValues();
  window.dispatchEvent(new Event("fashion-data-ready"));
} catch (error) {
  $("#broad-status").textContent = error.message;
}

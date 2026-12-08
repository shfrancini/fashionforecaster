// AI-assisted implementation; see ATTRIBUTION.md.
export const errorNumber = (n) => (Number.isFinite(n) ? n.toFixed(2) : "—");
export function referenceDescription(method) {
  return method === "seasonal_naive"
    ? "the value from the same month a year earlier"
    : method === "last_observation"
      ? "the last measured value"
      : method.replaceAll("_", " ");
}
// Saved forecast assessments.
export function assessmentFor(data, assessments, id, horizon, approach) {
  const d = data.audit.definitions.find((d) => d.id === id);
  if (!d) throw Error("Choose an available style.");
  const method =
    data.cohorts[d.cohort].selections[String(horizon)]["primary_" + approach];
  const a = assessments.records.find(
    (a) =>
      a.style_id === id && a.horizon === horizon && a.approach === approach,
  );
  const future = data.predictions.find(
    (r) =>
      r.style_id === id &&
      r.horizon === horizon &&
      r.method === method &&
      r.block === "future",
  );
  if (
    !a ||
    a.method !== method ||
    !future ||
    a.prediction !== future.prediction ||
    a.current !== future.current ||
    a.target !== future.target.slice(0, 7) ||
    a.cohort !== d.cohort ||
    a.measurement !== d.measurement
  )
    throw Error(
      "Forecast assessment is stale. Rebuild it before using this forecast.",
    );
  return a;
}
export function assessmentText(a) {
  const reference = referenceDescription(a.reference_baseline),
    verdict = a.beats_reference
      ? "Lower historical error than the reference"
      : "Did not beat the simple reference";
  return `${verdict}. This style’s test MAE: ${a.test_MAE.toFixed(2)} ${a.unit}; ${reference}: ${a.baseline_MAE.toFixed(2)} on the same ${a.test_months} months. ${a.flags
    .filter((flag) => !flag.startsWith("The selected learned model"))
    .map((flag) => flag.replace(" This is not a confidence interval.", ""))
    .join(
      " ",
    )} The projection is unscored; historical error is not a confidence interval.`;
}
export function changeText(before, after) {
  if (before === after) return "unchanged";
  const direction = after < before ? "lower" : "higher";
  return before === 0
    ? direction
    : `${(100 * Math.abs(after - before)) / before < 0.05 ? "less than 0.1" : ((100 * Math.abs(after - before)) / before).toFixed(1)}% ${direction}`;
}

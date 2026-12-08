// AI-assisted implementation; see ATTRIBUTION.md.
export function availableForecasts(rows, horizon, method, validationEnd) {
  return rows
    .filter(
      (r) =>
        r.horizon === horizon &&
        r.method === method &&
        (r.block === "future" ||
          (r.block === "test" && r.origin.slice(0, 7) >= validationEnd)),
    )
    .sort((a, b) => b.origin.localeCompare(a.origin));
}
export function historyThrough(rows, origin, target, reveal) {
  const end = reveal ? target : origin;
  return rows.filter((r) => r.month.slice(0, 10) <= end.slice(0, 10));
}

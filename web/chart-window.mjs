// AI-assisted implementation; see ATTRIBUTION.md.
export function fitWindow(count, start = 0, end = count - 1) {
  if (count < 2) return { start: 0, end: Math.max(0, count - 1) };
  const width = Math.min(
    count - 1,
    Math.max(Math.min(2, count - 1), end - start),
  );
  const left = Math.max(0, Math.min(count - 1 - width, start));
  return { start: Math.round(left), end: Math.round(left + width) };
}
export function zoomWindow(count, view, factor, anchor = 1) {
  const width = (view.end - view.start) * factor,
    pivot = view.start + (view.end - view.start) * anchor;
  return fitWindow(count, pivot - width * anchor, pivot + width * (1 - anchor));
}
export function panWindow(count, view, direction) {
  const step = Math.max(1, Math.round((view.end - view.start) / 2)) * direction;
  return fitWindow(count, view.start + step, view.end + step);
}

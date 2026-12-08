// AI-assisted implementation; see ATTRIBUTION.md.
export function dateTickIndices(count) {
  if (count <= 0) return [];
  if (count === 1) return [0];
  const last = count - 1,
    minimumGap = 100,
    position = (i) => (i * 928) / last;
  const ticks = [0],
    step = Math.max(1, Math.ceil(count / 6));
  for (let i = step; i < last; i += step) {
    if (
      position(i) - position(ticks.at(-1)) >= minimumGap &&
      position(last) - position(i) >= minimumGap
    )
      ticks.push(i);
  }
  return [...ticks, last];
}

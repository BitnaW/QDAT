// Share of the document (0..1) covered by accepted passages. Overlaps are merged
// so a passage coded twice is only counted once.
export function coverageOf(annotations, characterCount) {
  if (!characterCount) return 0;
  const spans = annotations
    .filter((a) => a.status === "accepted")
    .map((a) => [a.start_char, a.end_char])
    .sort((x, y) => x[0] - y[0]);
  let covered = 0;
  let end = 0;
  for (const [start, stop] of spans) {
    const from = Math.max(start, end);
    if (stop > from) covered += stop - from;
    end = Math.max(end, stop);
  }
  return Math.min(1, covered / characterCount);
}

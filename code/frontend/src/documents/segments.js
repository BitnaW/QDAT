// Splits a document's text into segments so overlapping annotations can be
// highlighted without repeating or dropping any text.

// Returns [{ start, end, annotations }] covering [0, textLength) exactly once,
// in order. Each segment lists the annotations covering it, in input order;
// segments with no annotation have `annotations: []`. Annotations with
// end <= start, or entirely outside the text, are ignored.
export function buildSegments(textLength, annotations) {
  const usable = annotations
    .map((annotation) => ({
      annotation,
      start: Math.max(0, annotation.start_char),
      end: Math.min(textLength, annotation.end_char),
    }))
    .filter(({ start, end }) => end > start);

  const boundaries = new Set([0, textLength]);
  for (const { start, end } of usable) {
    boundaries.add(start);
    boundaries.add(end);
  }
  const points = [...boundaries].sort((a, b) => a - b);

  const segments = [];
  for (let i = 0; i < points.length - 1; i += 1) {
    const start = points[i];
    const end = points[i + 1];
    if (end <= start) continue;
    segments.push({
      start,
      end,
      annotations: usable
        .filter((item) => item.start <= start && end <= item.end)
        .map((item) => item.annotation),
    });
  }
  return segments;
}

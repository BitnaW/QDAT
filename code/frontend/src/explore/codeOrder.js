// Codes in tree order (each parent followed by its children), with their depth.
export function codesInTreeOrder(codes) {
  const children = new Map();
  for (const code of codes) {
    const parent = codes.some((other) => other.id === code.parent_id) ? code.parent_id : null;
    children.set(parent, [...(children.get(parent) ?? []), code]);
  }
  const ordered = [];
  const visit = (parentId, depth) => {
    for (const code of children.get(parentId) ?? []) {
      ordered.push({ code, depth });
      visit(code.id, depth + 1);
    }
  };
  visit(null, 0);
  return ordered;
}

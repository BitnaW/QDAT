// Helpers for showing codes as a tree: children under their parent, by name.

const byName = (a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: "base" });

// Returns [{ code, depth }] in display order: each parent followed by its children.
export function flattenCodeTree(codes) {
  const ids = new Set(codes.map((code) => code.id));
  const children = new Map();
  for (const code of codes) {
    const parent = code.parent_id && ids.has(code.parent_id) ? code.parent_id : null;
    if (!children.has(parent)) children.set(parent, []);
    children.get(parent).push(code);
  }
  const rows = [];
  const visit = (parentId, depth) => {
    for (const code of [...(children.get(parentId) ?? [])].sort(byName)) {
      rows.push({ code, depth });
      visit(code.id, depth + 1);
    }
  };
  visit(null, 0);
  return rows;
}

export function truncate(text, length = 140) {
  return text.length > length ? `${text.slice(0, length - 1).trimEnd()}…` : text;
}

// Ids of every code below codeId, at any depth.
export function descendantIds(codes, codeId) {
  const found = new Set();
  const frontier = [codeId];
  while (frontier.length) {
    const current = frontier.pop();
    for (const code of codes) {
      if (code.parent_id === current && !found.has(code.id)) {
        found.add(code.id);
        frontier.push(code.id);
      }
    }
  }
  return found;
}

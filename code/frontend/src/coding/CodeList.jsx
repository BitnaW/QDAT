import { useState } from "react";
import { flattenCodeTree } from "./codeTree";

// Left pane of /codebook: every code, children indented under their parent.
export default function CodeList({ codes, selectedCode, onSelect, onAdd }) {
  const [filter, setFilter] = useState("");
  const names = new Map(codes.map((code) => [code.id, code.name]));
  const references = codes.reduce((sum, code) => sum + code.reference_count, 0);
  const needle = filter.trim().toLowerCase();
  const rows = flattenCodeTree(codes).filter(({ code }) => code.name.toLowerCase().includes(needle));

  return <section className="list-panel code-list-panel">
    <div className="panel-heading"><div><h2>Code system</h2><p>{codes.length} {codes.length === 1 ? "code" : "codes"} · {references} {references === 1 ? "reference" : "references"}</p></div><button className="icon-button add-button" aria-label="Add code" onClick={onAdd}>+</button></div>
    <label className="filter-input"><span className="icon" aria-hidden="true">⌕</span><input placeholder="Filter codes" value={filter} onChange={(event) => setFilter(event.target.value)} /></label>
    <div className="code-items">
      {rows.map(({ code, depth }) => {
        const details = [code.is_ai_generated && "AI-generated", code.parent_id && `↳ ${names.get(code.parent_id)}`].filter(Boolean);
        return <button
          className={`code-item ${selectedCode === code.id ? "selected" : ""} ${depth > 0 ? "child-code" : ""}`}
          style={depth > 1 ? { paddingLeft: `${7 + 14 * depth}px` } : undefined}
          key={code.id}
          onClick={() => onSelect(code.id)}
        >
          <span className="code-swatch" style={{ "--code-color": code.color }} />
          <span className="item-copy"><strong>{code.name}</strong><small>{details.length ? details.join(" · ") : "Code"}</small></span>
          {code.suggestion_count > 0 && <span className="review-badge">{code.suggestion_count} to review</span>}
          <span className="code-count">{code.reference_count}</span>
        </button>;
      })}
      {codes.length === 0 && <p className="empty-note">No codes yet. Add one to start coding.</p>}
      {codes.length > 0 && rows.length === 0 && <p className="empty-note">No codes match “{filter}”.</p>}
    </div>
    <button className="add-code" onClick={onAdd}>+ Add a code</button>
  </section>;
}

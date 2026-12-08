import { useEffect, useMemo, useState } from "react";
import { listAnnotations, mergeCodes, splitCode } from "../api";
import { descendantIds, flattenCodeTree, truncate } from "./codeTree";

// Modal to merge other codes into `code` (mode "merge") or move some of its
// passages to a new code (mode "split"). onDone receives the code to select afterwards.
export default function CodeRefactorDialog({ mode, code, codes, onDone, onCancel }) {
  const [chosen, setChosen] = useState(new Set());
  const [name, setName] = useState("");
  const [passages, setPassages] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (mode !== "split") return;
    listAnnotations({ codeId: code.id }).then(setPassages).catch((err) => setError(err.message));
  }, [mode, code.id]);

  // A code can take in any code except itself and the codes above it.
  const mergeRows = useMemo(() => {
    const above = new Set();
    for (let parent = code.parent_id; parent; parent = codes.find((c) => c.id === parent)?.parent_id) above.add(parent);
    return flattenCodeTree(codes).filter(({ code: row }) => row.id !== code.id && !above.has(row.id));
  }, [codes, code]);

  const toggle = (id) => setChosen((current) => {
    const next = new Set(current);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    return next;
  });

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    if (chosen.size === 0) {
      setError(mode === "merge" ? "Choose at least one code to merge." : "Choose at least one passage.");
      return;
    }
    if (mode === "split" && !name.trim()) {
      setError("Name is required.");
      return;
    }
    setBusy(true);
    try {
      if (mode === "merge") onDone(await mergeCodes(code.id, [...chosen]));
      else onDone(await splitCode(code.id, { name: name.trim(), annotationIds: [...chosen] }));
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  };

  const merging = mode === "merge";
  const childCount = merging ? [...chosen].reduce((sum, id) => sum + descendantIds(codes, id).size, 0) : 0;

  return <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onCancel()}>
    <form className="code-editor refactor-dialog" onSubmit={submit} onKeyDown={(event) => event.key === "Escape" && onCancel()} aria-label={merging ? "Merge codes" : "Split code"}>
      <h2>{merging ? `Merge into ${code.name}` : `Split ${code.name}`}</h2>
      {merging
        ? <p className="dialog-note">The chosen codes are removed. Their passages and child codes move to {code.name}.</p>
        : <label className="form-field"><span>New code name</span><input autoFocus required maxLength={120} value={name} onChange={(event) => setName(event.target.value)} /><small>The new code sits next to {code.name}. The passages you tick move to it.</small></label>}
      <div className="choice-list" role="group" aria-label={merging ? "Codes to merge" : "Passages to move"}>
        {merging && mergeRows.map(({ code: row, depth }) => <label className="choice-row" key={row.id} style={{ paddingLeft: `${8 + 14 * depth}px` }}>
          <input type="checkbox" checked={chosen.has(row.id)} onChange={() => toggle(row.id)} />
          <span className="code-swatch" style={{ "--code-color": row.color }} />
          <span className="choice-copy"><strong>{row.name}</strong><small>{row.reference_count} {row.reference_count === 1 ? "reference" : "references"}{row.suggestion_count > 0 ? ` · ${row.suggestion_count} to review` : ""}</small></span>
        </label>)}
        {merging && mergeRows.length === 0 && <p className="empty-note">There are no other codes to merge.</p>}
        {!merging && passages?.map((passage) => <label className="choice-row" key={passage.id}>
          <input type="checkbox" checked={chosen.has(passage.id)} onChange={() => toggle(passage.id)} />
          <span className="choice-copy"><strong>“{truncate(passage.selected_text, 110)}”</strong><small>{passage.filename}{passage.status === "suggested" ? " · suggestion" : ""}</small></span>
        </label>)}
        {!merging && passages?.length === 0 && <p className="empty-note">This code has no passages to move.</p>}
        {!merging && passages === null && !error && <p className="empty-note">Loading passages…</p>}
      </div>
      {childCount > 0 && <p className="dialog-note">{childCount} child {childCount === 1 ? "code moves" : "codes move"} under {code.name}.</p>}
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="form-actions">
        <button type="button" className="outline-button" onClick={onCancel}>Cancel</button>
        <button type="submit" className="primary-button" disabled={busy || chosen.size === 0}>{busy ? "Saving..." : merging ? `Merge ${chosen.size || ""}`.trim() : `Move ${chosen.size || ""} to new code`.replace("  ", " ")}</button>
      </div>
    </form>
  </div>;
}

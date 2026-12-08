import { useEffect, useMemo, useState } from "react";
import { reassignAnnotations } from "../api";
import { flattenCodeTree } from "./codeTree";
import useAcceptedAnnotations from "./useAcceptedAnnotations";

// Middle pane of /codebook: every accepted passage of the selected code, by file.
// Ticked passages can be moved to another code.
export default function CodeReferences({ code, codes, onOpenPassage, onMoved }) {
  const { annotations, error } = useAcceptedAnnotations(code?.id, codes);
  const [selected, setSelected] = useState(new Set());
  const [target, setTarget] = useState("");
  const [moveError, setMoveError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setSelected(new Set());
    setMoveError("");
  }, [code?.id, annotations]);

  const targets = useMemo(() => flattenCodeTree(codes).filter(({ code: row }) => row.id !== code?.id), [codes, code?.id]);

  if (!code) {
    return <section className="reader"><div className="document-page"><p className="empty-note">No codes yet. Add one to start coding.</p></div></section>;
  }

  const groups = [];
  for (const annotation of annotations) {
    const last = groups[groups.length - 1];
    if (last && last.documentId === annotation.document_id) last.items.push(annotation);
    else groups.push({ documentId: annotation.document_id, filename: annotation.filename, items: [annotation] });
  }

  const toggle = (id) => setSelected((current) => {
    const next = new Set(current);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    return next;
  });
  const move = async () => {
    if (!target || selected.size === 0) return;
    setBusy(true);
    setMoveError("");
    try {
      await reassignAnnotations([...selected], target);
      await onMoved?.();
    } catch (err) {
      setMoveError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return <section className="reader">
    <div className="reader-toolbar"><div><strong>{code.name}</strong><small>Coded passages · {annotations.length} {annotations.length === 1 ? "reference" : "references"}</small></div>
      {selected.size > 0 && <div className="move-bar">
        <span>{selected.size} selected</span>
        <label>Move to <select value={target} onChange={(event) => setTarget(event.target.value)}>
          <option value="">Choose a code…</option>
          {targets.map(({ code: row, depth }) => <option key={row.id} value={row.id}>{`${"  ".repeat(depth)}${row.name}`}</option>)}
        </select></label>
        <button className="accept-button" disabled={!target || busy} onClick={move}>{busy ? "Moving…" : "Move"}</button>
        <button className="quiet-button" onClick={() => setSelected(new Set())}>Clear</button>
      </div>}
    </div>
    <div className="document-page">
      <div className="document-heading"><span className="code-heading-swatch" style={{ "--code-color": code.color }} /><div><h1>{code.name}</h1><p>{code.description || "No definition yet."}</p></div></div>
      {(error || moveError) && <p className="search-error">{error || moveError}</p>}
      {annotations.length > 0 && <p className="reader-hint">Tick passages to move them to another code.</p>}
      {groups.map((group) => <div className="reference-group" key={group.documentId}>
        <h3>{group.filename} <span>{group.items.length}</span></h3>
        {group.items.map((annotation) => <div className="reference-row" key={annotation.id}>
          <input type="checkbox" aria-label="Select passage" checked={selected.has(annotation.id)} onChange={() => toggle(annotation.id)} />
          <button className="reference-passage" style={{ "--code-color": code.color }} onClick={() => onOpenPassage(annotation.document_id, annotation.start_char, annotation.end_char)}>
            {annotation.selected_text}
          </button>
        </div>)}
      </div>)}
      {annotations.length === 0 && !error && <p className="empty-note">No coded passages yet.</p>}
    </div>
  </section>;
}

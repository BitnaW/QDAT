import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { deleteCode, deleteCodeMovingPassages } from "../api";
import { descendantIds, flattenCodeTree, truncate } from "./codeTree";
import useAcceptedAnnotations from "./useAcceptedAnnotations";

// Right pane: details of the selected code, with edit, merge, split, delete and its references.
export default function CodeInspector({ code, codes, onEdit, onMerge, onSplit, onDeleted, onOpenPassage }) {
  const navigate = useNavigate();
  const { annotations, error: loadError } = useAcceptedAnnotations(code?.id, codes);
  const [confirming, setConfirming] = useState(false);
  const [moveTo, setMoveTo] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    setConfirming(false);
    setMoveTo("");
    setError("");
  }, [code?.id]);

  // Codes that will go when this one is deleted, and how many passages they hold.
  const doomed = useMemo(() => (code ? new Set([code.id, ...descendantIds(codes, code.id)]) : new Set()), [code, codes]);
  const passageCount = codes.filter((c) => doomed.has(c.id)).reduce((sum, c) => sum + c.reference_count + c.suggestion_count, 0);
  const moveTargets = flattenCodeTree(codes).filter(({ code: row }) => !doomed.has(row.id));

  if (!code) {
    return <aside className="inspector"><div className="inspector-heading"><span>Inspector</span></div>
      <div className="inspector-content"><p className="empty-note">Select a code to see its details, or use + to add your first code.</p></div>
    </aside>;
  }

  const documentCount = new Set(annotations.map((annotation) => annotation.document_id)).size;
  const childCount = doomed.size - 1;
  const remove = async (target) => {
    try {
      if (target) await deleteCodeMovingPassages(code.id, target);
      else await deleteCode(code.id);
      await onDeleted();
    } catch (err) {
      setError(err.message);
      setConfirming(false);
    }
  };

  return <aside className="inspector"><div className="inspector-heading"><span>Inspector</span></div>
    <div className="inspector-content">
      <div className="inspector-code-title"><span className="large-swatch" style={{ "--code-color": code.color }} /><div><h2>{code.name}</h2><p>{code.is_ai_generated ? "AI-generated code" : "Code"}</p></div></div>
      <div className="inspector-actions">
        {confirming && passageCount === 0
          ? <><button className="danger-button" onClick={() => remove(null)}>Confirm delete</button><button onClick={() => setConfirming(false)}>Cancel</button></>
          : <><button onClick={onEdit}>Edit</button><button onClick={onMerge} title="Merge other codes into this one">Merge</button><button onClick={onSplit} title="Move some passages to a new code">Split</button><button onClick={() => navigate(`/notes?about=code:${code.id}`)} title="Memos about this code">Notes</button><button onClick={() => setConfirming(true)}>Delete</button></>}
      </div>
      {confirming && passageCount === 0 && <p className="inspector-warning">{childCount > 0 ? `This also deletes its ${childCount} child ${childCount === 1 ? "code" : "codes"}.` : "Delete this code?"}</p>}
      {confirming && passageCount > 0 && <div className="delete-prompt" role="alertdialog" aria-label="Delete code">
        <p>{code.name}{childCount > 0 ? ` and its ${childCount} child ${childCount === 1 ? "code" : "codes"}` : ""} {childCount > 0 ? "have" : "has"} {passageCount} coded {passageCount === 1 ? "passage" : "passages"}. What should happen to {passageCount === 1 ? "it" : "them"}?</p>
        <label>Move to <select value={moveTo} onChange={(event) => setMoveTo(event.target.value)}>
          <option value="">Choose a code…</option>
          {moveTargets.map(({ code: row, depth }) => <option key={row.id} value={row.id}>{`${"  ".repeat(depth)}${row.name}`}</option>)}
        </select></label>
        <div className="delete-prompt-actions">
          <button className="accept-button" disabled={!moveTo} onClick={() => remove(moveTo)}>Move and delete code</button>
          <button className="danger-button" onClick={() => remove(null)}>Delete code and passages</button>
          <button className="quiet-button" onClick={() => setConfirming(false)}>Cancel</button>
        </div>
      </div>}
      {(error || loadError) && <p className="form-error">{error || loadError}</p>}
      <div className="inspector-stat"><strong>{code.reference_count}</strong><span>{code.reference_count === 1 ? "reference" : "references"} across {documentCount} {documentCount === 1 ? "document" : "documents"}</span></div>
      <div className="inspector-section"><h3>Definition</h3><p>{code.description || "No definition yet. Add one to improve autocoding."}</p></div>
      <div className="inspector-section"><h3>References</h3>
        {annotations.map((annotation) => <button className="reference" key={annotation.id} onClick={() => onOpenPassage(annotation.document_id, annotation.start_char, annotation.end_char)}>
          <strong>{annotation.filename}</strong><small>“{truncate(annotation.selected_text)}”</small>
        </button>)}
        {annotations.length === 0 && <p>No coded passages yet.</p>}
      </div>
    </div>
  </aside>;
}

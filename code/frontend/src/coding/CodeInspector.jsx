import { useEffect, useState } from "react";
import { deleteCode } from "../api";
import { truncate } from "./codeTree";
import useAcceptedAnnotations from "./useAcceptedAnnotations";

// Right pane: details of the selected code, with edit, delete and its references.
export default function CodeInspector({ code, codes, onEdit, onDeleted, onOpenPassage }) {
  const { annotations, error: loadError } = useAcceptedAnnotations(code?.id, codes);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setConfirming(false);
    setError("");
  }, [code?.id]);

  if (!code) {
    return <aside className="inspector"><div className="inspector-heading"><span>Inspector</span></div>
      <div className="inspector-content"><p className="empty-note">Select a code to see its details, or use + to add your first code.</p></div>
    </aside>;
  }

  const documentCount = new Set(annotations.map((annotation) => annotation.document_id)).size;
  const remove = async () => {
    try {
      await deleteCode(code.id);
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
        {confirming
          ? <><button className="danger-button" onClick={remove}>Confirm delete</button><button onClick={() => setConfirming(false)}>Cancel</button></>
          : <><button onClick={onEdit}>Edit</button><button onClick={() => setConfirming(true)}>Delete</button></>}
      </div>
      {confirming && <p className="inspector-warning">This also deletes its child codes and all their coded passages.</p>}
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

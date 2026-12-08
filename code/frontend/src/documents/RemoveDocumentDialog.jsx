import { useEffect, useRef, useState } from "react";

const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

// Says what goes with the document, built from the counts and leaving out zeros.
function describe(doc) {
  const { passage_count: passages = 0, code_count: codes = 0, suggestion_count: suggestions = 0, note_count: notes = 0 } = doc;
  const parts = [];
  if (passages > 0) {
    const across = codes > 0 ? ` across ${plural(codes, "code")}` : "";
    const and = suggestions > 0 ? ` and ${plural(suggestions, "suggestion")}` : "";
    parts.push(`${plural(passages, "coded passage")}${across}${and} will be removed from this document.`);
  } else if (suggestions > 0) {
    parts.push(`${plural(suggestions, "suggestion")} will be removed from this document.`);
  } else {
    parts.push("Nothing has been coded in this document yet.");
  }
  if (notes > 0) parts.push(`${plural(notes, "note")} about it will be hidden.`);
  parts.push("Your codes stay in the codebook. You can undo this with Ctrl+Z.");
  return parts.join(" ");
}

// Confirmation modal. onConfirm may throw; the message is shown in the dialog.
export default function RemoveDocumentDialog({ doc, onConfirm, onCancel }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const cancelRef = useRef(null);
  useEffect(() => cancelRef.current?.focus(), []);

  const confirm = async () => {
    setBusy(true);
    setError("");
    try {
      await onConfirm(doc);
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  };

  return <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && !busy && onCancel()}>
    <div className="code-editor" role="dialog" aria-label={`Remove ${doc.filename}`} onKeyDown={(event) => event.key === "Escape" && !busy && onCancel()}>
      <h2>Remove {doc.filename}?</h2>
      <p className="dialog-note">{describe(doc)}</p>
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="form-actions">
        <button ref={cancelRef} type="button" className="outline-button" onClick={onCancel} disabled={busy}>Cancel</button>
        <button type="button" className="danger-button" onClick={confirm} disabled={busy}>{busy ? "Removing…" : "Remove"}</button>
      </div>
    </div>
  </div>;
}

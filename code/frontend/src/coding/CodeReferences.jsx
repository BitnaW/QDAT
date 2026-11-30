import useAcceptedAnnotations from "./useAcceptedAnnotations";

// Middle pane of /codebook: every accepted passage of the selected code, by file.
export default function CodeReferences({ code, codes, onOpenPassage }) {
  const { annotations, error } = useAcceptedAnnotations(code?.id, codes);

  if (!code) {
    return <section className="reader"><div className="document-page"><p className="empty-note">No codes yet. Add one to start coding.</p></div></section>;
  }

  const groups = [];
  for (const annotation of annotations) {
    const last = groups[groups.length - 1];
    if (last && last.documentId === annotation.document_id) last.items.push(annotation);
    else groups.push({ documentId: annotation.document_id, filename: annotation.filename, items: [annotation] });
  }

  return <section className="reader">
    <div className="reader-toolbar"><div><strong>{code.name}</strong><small>Coded passages · {annotations.length} {annotations.length === 1 ? "reference" : "references"}</small></div></div>
    <div className="document-page">
      <div className="document-heading"><span className="code-heading-swatch" style={{ "--code-color": code.color }} /><div><h1>{code.name}</h1><p>{code.description || "No definition yet."}</p></div></div>
      {error && <p className="search-error">{error}</p>}
      {groups.map((group) => <div className="reference-group" key={group.documentId}>
        <h3>{group.filename} <span>{group.items.length}</span></h3>
        {group.items.map((annotation) => <button className="reference-passage" key={annotation.id} style={{ "--code-color": code.color }} onClick={() => onOpenPassage(annotation.document_id, annotation.start_char, annotation.end_char)}>
          {annotation.selected_text}
        </button>)}
      </div>)}
      {annotations.length === 0 && !error && <p className="empty-note">No coded passages yet.</p>}
    </div>
  </section>;
}

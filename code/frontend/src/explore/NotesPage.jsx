import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { createNote, deleteNote, listNotes, updateNote } from "../api";

const PROJECT = "project:";

function targetKey(note) {
  return `${note.target_type}:${note.target_id ?? ""}`;
}

function formatDate(iso) {
  return new Date(iso).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
}

// /notes: memos about the project, a document or a code. ?about=document:<id>
// (or code:<id>, project:) shows only the notes about that one thing.
export default function NotesPage({ documents, codes, onStatus }) {
  const [params, setParams] = useSearchParams();
  const about = params.get("about") ?? "";
  const [notes, setNotes] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [draft, setDraft] = useState(null);
  const [error, setError] = useState("");

  const targets = useMemo(() => [
    { key: PROJECT, label: "Project", group: "" },
    ...documents.map((doc) => ({ key: `document:${doc.id}`, label: doc.filename, group: "Documents" })),
    ...codes.map((code) => ({ key: `code:${code.id}`, label: code.name, group: "Codes" })),
  ], [documents, codes]);
  const targetLabel = (key) => targets.find((target) => target.key === key)?.label ?? "Project";

  const load = async () => {
    try {
      const loaded = await listNotes();
      setNotes(loaded);
      return loaded;
    } catch (err) {
      setError(err.message);
      return [];
    }
  };
  useEffect(() => { load(); }, []);

  const shown = about ? notes.filter((note) => targetKey(note) === about) : notes;
  const selected = notes.find((note) => note.id === selectedId) ?? null;

  // The editor holds a copy, so typing doesn't save until Save is pressed.
  useEffect(() => {
    if (selected) setDraft({ id: selected.id, target: targetKey(selected), title: selected.title, body: selected.body });
  }, [selectedId, notes]);

  const startNew = () => {
    setSelectedId(null);
    setDraft({ id: null, target: about || PROJECT, title: "", body: "" });
    setError("");
  };
  const dirty = draft && (draft.id === null ? draft.title.trim() || draft.body.trim() : draft.title !== selected?.title || draft.body !== selected?.body);

  const save = async () => {
    setError("");
    try {
      if (draft.id === null) {
        const [targetType, targetId] = draft.target.split(":");
        const created = await createNote({ targetType, targetId: targetId || null, title: draft.title, body: draft.body });
        await load();
        setSelectedId(created.id);
        onStatus("Note added. Press Ctrl+Z to undo.");
      } else {
        await updateNote(draft.id, { title: draft.title, body: draft.body });
        await load();
        onStatus("Note saved");
      }
    } catch (err) {
      setError(err.message);
    }
  };
  const remove = async () => {
    if (!selected) return;
    try {
      await deleteNote(selected.id);
      setSelectedId(null);
      setDraft(null);
      await load();
      onStatus("Note deleted. Press Ctrl+Z to undo.");
    } catch (err) {
      setError(err.message);
    }
  };

  const filterOptions = [{ key: "", label: "All notes" }, ...targets];
  return <div className="analysis-workspace notes-workspace">
    <div className="workspace-list"><section className="list-panel">
      <div className="panel-heading"><div><h2>Notes</h2></div><button className="icon-button add-button" aria-label="New note" title="New note" onClick={startNew}>+</button></div>
      <label className="filter-select"><span>Show</span><select value={about} onChange={(event) => { setParams(event.target.value ? { about: event.target.value } : {}); setSelectedId(null); setDraft(null); }}>
        {filterOptions.map((option, index) => (option.group && option.group !== filterOptions[index - 1]?.group
          ? [<option key={`${option.group}-label`} disabled>── {option.group} ──</option>, <option key={option.key} value={option.key}>{option.label}</option>]
          : <option key={option.key} value={option.key}>{option.label}</option>))}
      </select></label>
      <div className="list-items">
        {shown.map((note) => <button key={note.id} className={`note-item ${note.id === selectedId ? "selected" : ""}`} onClick={() => setSelectedId(note.id)}>
          <strong>{note.title || "Untitled note"}</strong>
          <small>{note.target_type === "project" ? "Project" : note.target_name} · {formatDate(note.updated_at)}</small>
          {note.body && <span>{note.body}</span>}
        </button>)}
        {shown.length === 0 && <p className="empty-note">{about ? `No notes about ${targetLabel(about)} yet.` : "No notes yet."} Use + to write one.</p>}
      </div>
    </section></div>
    <section className="note-editor">
      {draft ? <>
        <div className="panel-heading"><div><h2>{draft.id ? "Edit note" : "New note"}</h2></div>
          <div className="note-actions">{draft.id && <button className="btn-quiet" onClick={remove}>Delete</button>}<button className="btn-accept" disabled={!dirty} onClick={save}>{draft.id ? "Save" : "Add note"}</button></div></div>
        <div className="note-form">
          <label><span>About</span>{draft.id ? <b>{targetLabel(draft.target)}</b> : <select value={draft.target} onChange={(event) => setDraft({ ...draft, target: event.target.value })}>
            {targets.map((target, index) => (target.group && target.group !== targets[index - 1]?.group
              ? [<option key={`${target.group}-label`} disabled>── {target.group} ──</option>, <option key={target.key} value={target.key}>{target.label}</option>]
              : <option key={target.key} value={target.key}>{target.label}</option>))}
          </select>}</label>
          <input className="note-title" value={draft.title} maxLength={200} placeholder="Title" aria-label="Note title" onChange={(event) => setDraft({ ...draft, title: event.target.value })} />
          <textarea className="note-body" value={draft.body} placeholder="Write your memo…" aria-label="Note text" onChange={(event) => setDraft({ ...draft, body: event.target.value })} onKeyDown={(event) => { if ((event.ctrlKey || event.metaKey) && event.key === "s") { event.preventDefault(); if (dirty) save(); } }} />
          {error && <p className="search-error">{error}</p>}
          {selected && <p className="note-meta">Created {formatDate(selected.created_at)} · Last saved {formatDate(selected.updated_at)}</p>}
        </div>
      </> : null}
    </section>
  </div>;
}

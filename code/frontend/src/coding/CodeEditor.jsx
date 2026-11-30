import { useState } from "react";
import { createCode, updateCode } from "../api";

// Modal form to create a code (code = null) or edit an existing one.
export default function CodeEditor({ code, codes, onSaved, onCancel }) {
  const editing = Boolean(code);
  const [name, setName] = useState(code?.name ?? "");
  const [description, setDescription] = useState(code?.description ?? "");
  const [color, setColor] = useState(code?.color ?? "#2f7f78");
  const [colorTouched, setColorTouched] = useState(false);
  const [parentId, setParentId] = useState(code?.parent_id ?? "");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const parentOptions = codes
    .filter((option) => option.id !== code?.id)
    .sort((a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: "base" }));

  const save = async (event) => {
    event.preventDefault();
    if (!name.trim()) {
      setError("Name is required.");
      return;
    }
    const fields = {
      name: name.trim(),
      description: description.trim() || null,
      parent_id: parentId || null,
    };
    // A new code without a chosen color gets the next palette color from the backend.
    if (editing || colorTouched) fields.color = color;
    setSaving(true);
    setError("");
    try {
      onSaved(editing ? await updateCode(code.id, fields) : await createCode(fields));
    } catch (err) {
      setError(err.message);
      setSaving(false);
    }
  };

  return <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onCancel()}>
    <form className="code-editor" onSubmit={save} onKeyDown={(event) => event.key === "Escape" && onCancel()} aria-label={editing ? "Edit code" : "New code"}>
      <h2>{editing ? "Edit code" : "New code"}</h2>
      <label className="form-field"><span>Name</span><input autoFocus required maxLength={120} value={name} onChange={(event) => setName(event.target.value)} /></label>
      <label className="form-field"><span>Definition</span><textarea rows={4} value={description} onChange={(event) => setDescription(event.target.value)} /><small>Autocoding uses this to find matching passages.</small></label>
      <div className="form-row">
        <label className="form-field"><span>Color</span><input type="color" value={color} onChange={(event) => { setColor(event.target.value); setColorTouched(true); }} /></label>
        <label className="form-field form-grow"><span>Parent</span><select value={parentId} onChange={(event) => setParentId(event.target.value)}>
          <option value="">None</option>
          {parentOptions.map((option) => <option key={option.id} value={option.id}>{option.name}</option>)}
        </select></label>
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="form-actions">
        <button type="button" className="outline-button" onClick={onCancel}>Cancel</button>
        <button type="submit" className="primary-button" disabled={saving}>{saving ? "Saving..." : "Save"}</button>
      </div>
    </form>
  </div>;
}

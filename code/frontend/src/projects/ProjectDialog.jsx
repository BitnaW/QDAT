import { useState } from "react";
import { createProject, openProject, renameProject } from "../api";

// Modal to create a project (mode "new") or open and rename projects (mode "open").
// onSwitched receives the new project list after a project is created or opened.
export default function ProjectDialog({ mode, projects, onSwitched, onRenamed, onCancel }) {
  const [name, setName] = useState("");
  const [renaming, setRenaming] = useState(null); // { id, name }
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const run = async (action) => {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const create = (event) => {
    event.preventDefault();
    if (!name.trim()) {
      setError("Name is required.");
      return;
    }
    run(async () => onSwitched(await createProject(name.trim())));
  };
  const open = (id) => run(async () => onSwitched(await openProject(id)));
  const saveName = (event) => {
    event.preventDefault();
    run(async () => {
      onRenamed(await renameProject(renaming.id, renaming.name.trim()));
      setRenaming(null);
    });
  };

  const close = (event) => event.key === "Escape" && onCancel();

  if (mode === "new") {
    return <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onCancel()}>
      <form className="code-editor" onSubmit={create} onKeyDown={close} aria-label="New project">
        <h2>New project</h2>
        <label className="form-field"><span>Name</span><input autoFocus required maxLength={120} value={name} onChange={(event) => setName(event.target.value)} /></label>
        {error && <p className="form-error" role="alert">{error}</p>}
        <div className="form-actions">
          <button type="button" className="outline-button" onClick={onCancel}>Cancel</button>
          <button type="submit" className="primary-button" disabled={busy}>{busy ? "Creating..." : "Create and open"}</button>
        </div>
      </form>
    </div>;
  }

  return <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onCancel()}>
    <div className="code-editor project-picker" role="dialog" aria-label="Open project" onKeyDown={close}>
      <h2>Open project</h2>
      <div className="project-list">
        {projects.projects.map((project) => {
          const current = project.id === projects.active_id;
          if (renaming?.id === project.id) {
            return <form className="project-row" key={project.id} onSubmit={saveName}>
              <input autoFocus maxLength={120} value={renaming.name} onChange={(event) => setRenaming({ ...renaming, name: event.target.value })} aria-label="Project name" />
              <button type="submit" className="accept-button" disabled={busy || !renaming.name.trim()}>Save</button>
              <button type="button" className="quiet-button" onClick={() => setRenaming(null)}>Cancel</button>
            </form>;
          }
          return <div className={`project-row ${current ? "current" : ""}`} key={project.id}>
            <span className="project-copy"><strong>{project.name}</strong><small>{current ? "Open now" : `Created ${new Date(project.created_at).toLocaleDateString()}`}</small></span>
            <button className="quiet-button" onClick={() => setRenaming({ id: project.id, name: project.name })}>Rename</button>
            {!current && <button className="accept-button" disabled={busy} onClick={() => open(project.id)}>Open</button>}
          </div>;
        })}
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="form-actions">
        <button type="button" className="outline-button" onClick={onCancel}>Close</button>
      </div>
    </div>
  </div>;
}

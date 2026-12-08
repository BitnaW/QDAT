import { useCallback, useEffect, useRef, useState } from "react";
import { NavLink, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { DATA_CHANGED_EVENT, createAnnotation, deleteDocument, getDocument, getHistory, listCodes, listDocuments, listProjects, redo, undo, uploadDocument } from "./api";
import AutocodePage from "./autocode/AutocodePage";
import CodeEditor from "./coding/CodeEditor";
import CodeInspector from "./coding/CodeInspector";
import CodeList from "./coding/CodeList";
import CodeRefactorDialog from "./coding/CodeRefactorDialog";
import CodeReferences from "./coding/CodeReferences";
import DocumentMenu from "./documents/DocumentMenu";
import DocumentReader from "./documents/DocumentReader";
import RemoveDocumentDialog from "./documents/RemoveDocumentDialog";
import { fileTypeLabel } from "./documents/fileType";
import MatrixPage from "./explore/MatrixPage";
import NotesPage from "./explore/NotesPage";
import ReportPage from "./explore/ReportPage";
import ProjectDialog from "./projects/ProjectDialog";
import SearchPage, { INITIAL_SEARCH } from "./search/SearchPage";

function Icon({ children }) {
  return <span className="icon" aria-hidden="true">{children}</span>;
}

function SideNav({ projectName, documentCount, codeCount, pendingCount, onNewProject, onOpenProject, collapsed, onToggle }) {
  const [dataExpanded, setDataExpanded] = useState(false);
  const [codingExpanded, setCodingExpanded] = useState(false);
  return (
    <aside className={`side-nav ${collapsed ? "collapsed" : ""}`}>
      <div className="brand"><div><span className="brand-name">QDAT</span>{projectName && <button className="brand-project" title="Open another project" onClick={onOpenProject}>{projectName} ▾</button>}</div><button className="sidebar-minimize" onClick={onToggle} aria-label={collapsed ? "Expand navigation" : "Minimize navigation"}>{collapsed ? "»" : "«"}</button></div>
      <div className="nav-section-label quick-access-label">Quick access</div>
      <button className="new-project" onClick={onNewProject}><span>+</span><b>New project</b></button>
      <div className="nav-section-label category-label"><span>Import</span></div>
      <div className="sidebar-group">
        <button className="sidebar-group-title" aria-expanded={dataExpanded} onClick={() => setDataExpanded((expanded) => !expanded)}><span className="group-caret">{dataExpanded ? "⌄" : "›"}</span><Icon>▣</Icon>Data</button>
        {dataExpanded && <nav className="primary-nav">
          <NavLink to="/documents"><span>Documents</span> <span className="nav-count">{documentCount}</span></NavLink>
        </nav>}
      </div>
      <div className="nav-section-label category-label"><span>Organize</span></div>
      <div className="sidebar-group">
        <button className="sidebar-group-title" aria-expanded={codingExpanded} onClick={() => setCodingExpanded((expanded) => !expanded)}><span className="group-caret">{codingExpanded ? "⌄" : "›"}</span><Icon>▤</Icon>Coding</button>
        {codingExpanded && <nav className="primary-nav">
          <NavLink to="/codebook"><span>Codes</span> <span className="nav-count">{codeCount}</span></NavLink>
          <NavLink to="/autocode"><span>Autocode</span> {pendingCount > 0 && <span className="nav-count pending-count" title="Suggestions to review">{pendingCount}</span>}</NavLink>
          <button className="sidebar-nav-item"><span>Sentiment</span></button>
        </nav>}
        <NavLink to="/notes" className="sidebar-subsection-title"><Icon>▤</Icon>Notes</NavLink>
      </div>
      <div className="nav-section-label category-label"><span>Explore</span></div>
      <div className="sidebar-group">
        <NavLink to="/search" className="sidebar-subsection-title"><Icon>⌕</Icon>Queries</NavLink>
        <NavLink to="/visualizations" className="sidebar-subsection-title"><Icon>▦</Icon>Visualizations</NavLink>
        <NavLink to="/reports" className="sidebar-subsection-title"><Icon>▥</Icon>Reports</NavLink>
      </div>
    </aside>
  );
}

const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
// Second line of a document row: how much of it is coded.
const codingLine = (doc) => (doc.passage_count > 0 ? `${plural(doc.code_count, "code")} · ${plural(doc.passage_count, "passage")}` : "Not coded yet");

function DocumentList({ documents, selected, onSelect, onAdd, onDelete }) {
  const [filter, setFilter] = useState("");
  const [removing, setRemoving] = useState(null);
  const filterRef = useRef(null);
  // "/" jumps to the filter box, as the hint in the box says.
  useEffect(() => {
    const onKey = (event) => {
      if (event.key !== "/" || isTyping(event.target)) return;
      event.preventDefault();
      filterRef.current?.focus();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  const needle = filter.trim().toLowerCase();
  const shown = needle ? documents.filter((doc) => doc.filename.toLowerCase().includes(needle)) : documents;
  return <section className="list-panel">
    <div className="panel-heading"><div><h2>Documents</h2></div><button className="icon-button add-button" aria-label="Add documents" title="Add documents (or drop them anywhere)" onClick={onAdd}>+</button></div>
    <label className="filter-input"><Icon>⌕</Icon><input ref={filterRef} value={filter} onChange={(event) => setFilter(event.target.value)} onKeyDown={(event) => event.key === "Escape" && setFilter("")} placeholder="Search documents" aria-label="Filter documents by name" /><kbd>/</kbd></label>
    <div className="list-items">{shown.map((doc) => <div className={`document-item ${selected === doc.id ? "selected" : ""}`} key={doc.id} role="button" tabIndex={0} onClick={() => onSelect(doc.id)} onKeyDown={(event) => event.key === "Enter" && event.target === event.currentTarget && onSelect(doc.id)}>
      <span className="file-icon">{fileTypeLabel(doc.filename)}</span><span className="item-copy" title={`${doc.sentence_count} sentences · ${doc.character_count.toLocaleString()} characters`}><strong>{doc.filename}</strong><small>{codingLine(doc)}{doc.suggestion_count > 0 && <span className="count-pill">{doc.suggestion_count} suggested</span>}</small></span>
      <DocumentMenu doc={doc} onOpen={() => onSelect(doc.id)} onRemove={() => setRemoving(doc)} />
    </div>)}
    {documents.length === 0 && <p className="empty-note">No documents yet. Use + or drop files here to add them.</p>}
    {documents.length > 0 && shown.length === 0 && <p className="empty-note">No document names match “{filter}”.</p>}</div>
    {removing && <RemoveDocumentDialog doc={removing} onCancel={() => setRemoving(null)} onConfirm={async (doc) => { await onDelete(doc); setRemoving(null); }} />}
  </section>;
}

// True when keys go to a text box, where Ctrl+Z should undo typing instead.
function isTyping(target) {
  return Boolean(target?.closest?.("input, textarea, select, [contenteditable='true']"));
}

function HomeRibbon({ onImport, history, onUndo, onRedo, onNewProject, onOpenProject }) {
  const navigate = useNavigate();
  const undoTitle = history.can_undo ? `Undo ${history.undo_label} (Ctrl+Z)` : "Nothing to undo";
  const redoTitle = history.can_redo ? `Redo ${history.redo_label} (Ctrl+Y)` : "Nothing to redo";
  return <div className="home-ribbon">
    <div className="ribbon-tabs"><div className="ribbon-tab-list" /><div className="ribbon-actions"><button className="ribbon-icon-button" aria-label={undoTitle} title={undoTitle} disabled={!history.can_undo} onClick={onUndo}>↶</button><button className="ribbon-icon-button" aria-label={redoTitle} title={redoTitle} disabled={!history.can_redo} onClick={onRedo}>↷</button><span className="divider" /><button className="ribbon-import" onClick={onImport}><Icon>↑</Icon> Import</button></div></div>
    <div className="ribbon-toolbar">
      <div className="ribbon-command-group"><span className="ribbon-label">Project</span><div className="ribbon-command-stack"><button className="ribbon-action" onClick={onNewProject}><b>＋</b><span>New</span></button><button className="ribbon-action" onClick={onOpenProject}><b>▣</b><span>Open project</span></button></div></div>
      <div className="ribbon-command-group"><span className="ribbon-label">Analyze</span><div className="ribbon-command-stack"><button className="ribbon-action" onClick={() => navigate("/search")}><b>⌕</b><span>Find in project</span></button><button className="ribbon-action" onClick={() => navigate("/autocode")}><b>✦</b><span>Autocode</span></button></div></div>
    </div>
  </div>;
}

function Overview({ documents, codes, projectName }) {
  const references = codes.reduce((sum, code) => sum + code.reference_count, 0);
  return <div className="overview-page"><div className="welcome-row"><div><p className="eyebrow">Project home</p><h1>{projectName || "Overview"}</h1></div></div>
    <div className="home-layout"><section className="home-detail"><div className="home-summary-grid"><div><strong>{documents.length}</strong><span>Sources</span></div><div><strong>{codes.length}</strong><span>Codes</span></div><div><strong>{references}</strong><span>References</span></div></div><div className="detail-section"><div className="card-title"><h2>Recent items</h2></div>{documents.slice(0, 3).map((doc) => <NavLink to="/documents" className="recent-item" key={doc.id}><span className="file-icon">{fileTypeLabel(doc.filename)}</span><span><strong>{doc.filename}</strong><small>{doc.sentence_count} sentences</small></span><b>›</b></NavLink>)}</div></section></div>
  </div>;
}

// Shows each file being added: a bar while it is sent, then a moving bar while
// the server reads the text and builds the search index.
function UploadPanel({ uploads, onDismiss }) {
  const busy = uploads.some((item) => item.state === "waiting" || item.state === "uploading" || item.state === "processing");
  const done = uploads.filter((item) => item.state === "done").length;
  const label = { waiting: "Waiting", processing: "Processing...", done: "Added", failed: "Failed" };
  return <section className="upload-panel" role="status" aria-live="polite">
    <header><strong>{busy ? `Adding documents (${done} of ${uploads.length})` : "Upload finished"}</strong>{!busy && <button type="button" className="text-button" onClick={onDismiss}>Close</button>}</header>
    <ul>{uploads.map((item) => <li key={item.id} className={`upload-item ${item.state}`}>
      <div className="upload-row"><span className="upload-name" title={item.name}>{item.name}</span><span className="upload-state">{item.state === "uploading" ? `${Math.round(item.progress * 100)}%` : label[item.state]}</span></div>
      <div className={`upload-bar ${item.state === "processing" ? "indeterminate" : ""}`}><span style={{ width: `${item.state === "processing" ? 100 : Math.round(item.progress * 100)}%` }} /></div>
      {item.error && <p className="upload-error">{item.error}</p>}
    </li>)}</ul>
  </section>;
}

function App() {
  const [selectedDocument, setSelectedDocument] = useState(null);
  const [codes, setCodes] = useState([]);
  const [selectedCode, setSelectedCode] = useState(null);
  const [codeRefactor, setCodeRefactor] = useState(null); // null, "merge" or "split" for the selected code
  const [codeEditor, setCodeEditor] = useState(null);
  const [pendingCoding, setPendingCoding] = useState(null); // text to code with the code being created // null, { code: null } to create, or { code } to edit
  const [focusPassage, setFocusPassage] = useState(null);
  const [search, setSearch] = useState(INITIAL_SEARCH);
  const [navCollapsed, setNavCollapsed] = useState(false);
  const [workspaceListWidth, setWorkspaceListWidth] = useState(255);
  const location = useLocation();
  const navigate = useNavigate();
  const [documents, setDocuments] = useState([]);
  const [documentDetail, setDocumentDetail] = useState(null);
  const [status, setStatus] = useState("");
  const [history, setHistory] = useState({ can_undo: false, can_redo: false });
  // Bumped after Undo or Redo so every view reloads its data from the backend.
  const [dataVersion, setDataVersion] = useState(0);
  const [dragging, setDragging] = useState(false);
  const [uploads, setUploads] = useState([]);
  const [projects, setProjects] = useState({ active_id: null, projects: [] });
  const [projectDialog, setProjectDialog] = useState(null); // null, "new" or "open"
  const fileInput = useRef(null);

  // Keeps the selection when the document still exists, otherwise picks the first.
  const reloadDocuments = useCallback(async () => {
    const loaded = await listDocuments();
    setDocuments(loaded);
    setSelectedDocument((current) => (loaded.some((doc) => doc.id === current) ? current : loaded[0]?.id ?? null));
    return loaded;
  }, []);

  useEffect(() => {
    reloadDocuments().catch((err) => setStatus(`Cannot reach the backend: ${err.message}`));
  }, [reloadDocuments]);

  useEffect(() => {
    listProjects().then(setProjects).catch(() => {});
  }, []);
  const projectName = projects.projects.find((project) => project.id === projects.active_id)?.name ?? "";

  const refreshHistory = useCallback(() => {
    getHistory().then(setHistory).catch(() => {});
  }, []);

  useEffect(() => {
    refreshHistory();
    window.addEventListener(DATA_CHANGED_EVENT, refreshHistory);
    return () => window.removeEventListener(DATA_CHANGED_EVENT, refreshHistory);
  }, [refreshHistory]);

  const reloadCodes = useCallback(async () => {
    const loaded = await listCodes();
    setCodes(loaded);
    setSelectedCode((current) => (loaded.some((code) => code.id === current) ? current : loaded[0]?.id ?? null));
    // Document counts change whenever codes or passages do, so refresh them together.
    reloadDocuments().catch(() => {});
    return loaded;
  }, [reloadDocuments]);

  useEffect(() => {
    reloadCodes().catch((err) => setStatus(`Cannot reach the backend: ${err.message}`));
  }, [reloadCodes]);

  useEffect(() => {
    if (!selectedDocument) {
      setDocumentDetail(null);
      return;
    }
    getDocument(selectedDocument).then(setDocumentDetail).catch((err) => setStatus(err.message));
  }, [selectedDocument, dataVersion]);

  // Uploads one file at a time. A file that fails is reported and the rest still upload.
  // Each file's progress is shown in the upload panel.
  const uploadFiles = async (files) => {
    if (files.length === 0) return;
    const batch = Date.now();
    const ids = files.map((file, index) => `${batch}-${index}`);
    const setItem = (id, changes) => setUploads((items) => items.map((item) => (item.id === id ? { ...item, ...changes } : item)));
    setUploads((items) => [...items.filter((item) => item.state === "uploading" || item.state === "processing" || item.state === "waiting"), ...files.map((file, index) => ({ id: ids[index], name: file.name, state: "waiting", progress: 0 }))]);
    let lastUploaded = null;
    const failures = [];
    for (const [index, file] of files.entries()) {
      const id = ids[index];
      setStatus(`Adding ${file.name}${files.length > 1 ? ` (${index + 1} of ${files.length})` : ""}...`);
      setItem(id, { state: "uploading" });
      try {
        lastUploaded = await uploadDocument(file, (fraction) => setItem(id, fraction >= 1 ? { state: "processing", progress: 1 } : { progress: fraction }));
        setItem(id, { state: "done", progress: 1 });
      } catch (err) {
        failures.push(`${file.name}: ${err.message}`);
        setItem(id, { state: "failed", error: err.message });
      }
    }
    const uploaded = files.length - failures.length;
    if (failures.length === 0) setStatus(uploaded === 1 ? `Added ${lastUploaded.filename}` : `Added ${uploaded} documents`);
    else setStatus(`Added ${uploaded} of ${files.length} documents. ${failures.join(" · ")}`);
    // Finished files leave the panel after a moment; failed ones stay until dismissed.
    setTimeout(() => setUploads((items) => items.filter((item) => !(ids.includes(item.id) && item.state === "done"))), 2500);
    await reloadDocuments().catch((err) => setStatus(err.message));
    if (lastUploaded) {
      setSelectedDocument(lastUploaded.id);
      navigate("/documents");
    }
  };
  const handleFiles = (event) => {
    const files = Array.from(event.target.files);
    event.target.value = "";
    uploadFiles(files);
  };
  const removeDocument = async (doc) => {
    try {
      await deleteDocument(doc.id);
      setStatus(`Removed ${doc.filename}. Press Ctrl+Z to undo.`);
      // A focused passage may point into the removed document.
      setFocusPassage((current) => (current?.documentId === doc.id ? null : current));
      await reloadDocuments();
      await reloadCodes();
    } catch (err) {
      setStatus(`Could not remove ${doc.filename}: ${err.message}`);
      throw err; // the dialog shows it too
    }
  };

  const runHistory = useCallback(async (action) => {
    try {
      const result = await (action === "undo" ? undo() : redo());
      setHistory(result);
      setStatus(`${action === "undo" ? "Undid" : "Redid"} ${result.done}`);
      await Promise.all([reloadDocuments(), reloadCodes()]);
      setDataVersion((version) => version + 1);
    } catch (err) {
      setStatus(err.message);
      refreshHistory();
    }
  }, [reloadDocuments, reloadCodes, refreshHistory]);

  // After a project is created or opened, every view starts over with its data.
  const projectSwitched = async (list) => {
    setProjects(list);
    setProjectDialog(null);
    setSearch(INITIAL_SEARCH);
    setFocusPassage(null);
    setSelectedCode(null);
    const name = list.projects.find((project) => project.id === list.active_id)?.name;
    try {
      await Promise.all([reloadDocuments(), reloadCodes()]);
      setStatus(`Opened ${name}`);
    } catch (err) {
      setStatus(err.message);
    }
    refreshHistory();
    setDataVersion((version) => version + 1);
    navigate("/");
  };

  // Ctrl+Z undoes and Ctrl+Y or Ctrl+Shift+Z redoes, except while typing in a box.
  useEffect(() => {
    const onKey = (event) => {
      if (!(event.ctrlKey || event.metaKey) || event.altKey || isTyping(event.target)) return;
      const key = event.key.toLowerCase();
      if (key === "z" && !event.shiftKey) {
        event.preventDefault();
        runHistory("undo");
      } else if (key === "y" || (key === "z" && event.shiftKey)) {
        event.preventDefault();
        runHistory("redo");
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [runHistory]);

  // Files can be dropped anywhere in the window.
  const hasFiles = (event) => Array.from(event.dataTransfer?.types ?? []).includes("Files");
  const dragOver = (event) => {
    if (!hasFiles(event)) return;
    event.preventDefault();
    setDragging(true);
  };
  const dragLeave = (event) => {
    if (!event.currentTarget.contains(event.relatedTarget)) setDragging(false);
  };
  const drop = (event) => {
    if (!hasFiles(event)) return;
    event.preventDefault();
    setDragging(false);
    uploadFiles(Array.from(event.dataTransfer.files));
  };
  // A focused passage belongs to one visit to the Documents view: drop it when the
  // user leaves Documents, so reopening a document later doesn't re-flash it.
  useEffect(() => {
    if (location.pathname !== "/documents") setFocusPassage(null);
  }, [location.pathname]);
  const selectDocument = (documentId) => {
    setSelectedDocument(documentId);
    setFocusPassage(null);
  };
  const openPassage = (documentId, startChar, endChar) => {
    setSelectedDocument(documentId);
    setFocusPassage({ documentId, startChar, endChar });
    navigate("/documents");
  };
  const codeSaved = async (saved) => {
    if (!codeEditor?.code && pendingCoding) {
      await createAnnotation({ document_id: pendingCoding.documentId, code_id: saved.id, start_char: pendingCoding.startChar, end_char: pendingCoding.endChar }).catch((err) => setStatus(err.message));
    }
    setPendingCoding(null);
    if (!codeEditor?.code) setSearch((current) => ({ ...current, codeId: saved.id }));
    setCodeEditor(null);
    await reloadCodes().catch((err) => setStatus(err.message));
    setSelectedCode(saved.id);
  };
  const activeCode = codes.find((code) => code.id === selectedCode) ?? null;
  const workspace = location.pathname === "/documents" || location.pathname === "/codebook";
  const importDocument = () => fileInput.current?.click();
  const resizeWorkspaceList = (event) => {
    event.preventDefault();
    const startX = event.clientX;
    const startWidth = workspaceListWidth;
    const handlePointerMove = (moveEvent) => {
      setWorkspaceListWidth(Math.min(420, Math.max(190, startWidth + moveEvent.clientX - startX)));
    };
    const stopResizing = () => {
      window.removeEventListener("pointermove", handlePointerMove);
      window.removeEventListener("pointerup", stopResizing);
    };
    window.addEventListener("pointermove", handlePointerMove);
    window.addEventListener("pointerup", stopResizing);
  };
  return <div className="app-frame" onDragOver={dragOver} onDragLeave={dragLeave} onDrop={drop}>{dragging && <div className="drop-overlay"><div><strong>Drop files to add them</strong><span>.txt, .md, .pdf or .docx</span></div></div>}<input ref={fileInput} type="file" accept=".txt,.md,.pdf,.docx" multiple hidden onChange={handleFiles} /><HomeRibbon onImport={importDocument} history={history} onUndo={() => runHistory("undo")} onRedo={() => runHistory("redo")} onNewProject={() => setProjectDialog("new")} onOpenProject={() => setProjectDialog("open")} /><div className="app-shell"><SideNav projectName={projectName} onOpenProject={() => setProjectDialog("open")} documentCount={documents.length} codeCount={codes.length} pendingCount={codes.reduce((sum, code) => sum + code.suggestion_count, 0)} collapsed={navCollapsed} onToggle={() => setNavCollapsed((value) => !value)} onNewProject={() => setProjectDialog("new")} /><div className="app-main"><main className="content" key={dataVersion}>{location.pathname === "/" ? <Overview documents={documents} codes={codes} projectName={projectName} /> : location.pathname === "/search" ? <SearchPage search={search} setSearch={setSearch} openPassage={openPassage} codes={codes} reloadCodes={reloadCodes} onNewCode={() => setCodeEditor({ code: null })} /> : location.pathname === "/notes" ? <NotesPage documents={documents} codes={codes} onStatus={setStatus} /> : location.pathname === "/visualizations" ? <MatrixPage openPassage={openPassage} /> : location.pathname === "/reports" ? <ReportPage projectName={projectName} openPassage={openPassage} /> : location.pathname === "/autocode" ? <AutocodePage codes={codes} documents={documents} reloadCodes={reloadCodes} openPassage={openPassage} /> : workspace ? <div className="analysis-workspace" style={{ "--workspace-list-width": `${workspaceListWidth}px` }}><div className="workspace-list">{location.pathname === "/documents" ? <DocumentList documents={documents} selected={selectedDocument} onSelect={selectDocument} onAdd={importDocument} onDelete={removeDocument} /> : <CodeList codes={codes} selectedCode={selectedCode} onSelect={setSelectedCode} onAdd={() => setCodeEditor({ code: null })} />}</div><button className="workspace-resizer" onPointerDown={resizeWorkspaceList} aria-label="Resize list panel" />{location.pathname === "/documents" ? <DocumentReader doc={documentDetail} codes={codes} focusPassage={focusPassage} reloadCodes={reloadCodes} onNewCode={(span) => { setPendingCoding(span); setCodeEditor({ code: null }); }} /> : <CodeReferences code={activeCode} codes={codes} onOpenPassage={openPassage} onMoved={() => reloadCodes().catch((err) => setStatus(err.message))} />}{location.pathname !== "/documents" && <CodeInspector code={activeCode} codes={codes} onEdit={() => setCodeEditor({ code: activeCode })} onMerge={() => setCodeRefactor("merge")} onSplit={() => setCodeRefactor("split")} onDeleted={reloadCodes} onOpenPassage={openPassage} />}</div> : <Overview documents={documents} codes={codes} projectName={projectName} />}</main>{projectDialog && <ProjectDialog mode={projectDialog} projects={projects} onSwitched={projectSwitched} onRenamed={setProjects} onCancel={() => setProjectDialog(null)} />}{codeRefactor && activeCode && <CodeRefactorDialog mode={codeRefactor} code={activeCode} codes={codes} onCancel={() => setCodeRefactor(null)} onDone={async (result) => { setCodeRefactor(null); await reloadCodes().catch((err) => setStatus(err.message)); setSelectedCode(result.id); }} />}{codeEditor && <CodeEditor code={codeEditor.code} codes={codes} onSaved={codeSaved} onCancel={() => { setCodeEditor(null); setPendingCoding(null); }} />}{uploads.length > 0 && <UploadPanel uploads={uploads} onDismiss={() => setUploads((items) => items.filter((item) => item.state !== "done" && item.state !== "failed"))} />}<footer className="status-bar"><span><i className="online-dot" /> {status || "All changes saved"}</span><span>{projectName ? `${projectName} · ` : ""}QDAT local workspace · v0.1.0</span></footer></div></div></div>;
}

export default App;

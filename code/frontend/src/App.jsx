import { useCallback, useEffect, useRef, useState } from "react";
import { NavLink, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { getDocument, listCodes, listDocuments, searchSentences, uploadDocument } from "./api";
import AutocodePage from "./autocode/AutocodePage";
import CodeEditor from "./coding/CodeEditor";
import CodeInspector from "./coding/CodeInspector";
import CodeList from "./coding/CodeList";
import CodeReferences from "./coding/CodeReferences";
import DocumentReader from "./documents/DocumentReader";
import { fileTypeLabel } from "./documents/fileType";

function Icon({ children }) {
  return <span className="icon" aria-hidden="true">{children}</span>;
}

function SideNav({ documentCount, codeCount, pendingCount, onNewProject, collapsed, onToggle }) {
  const [dataExpanded, setDataExpanded] = useState(false);
  const [codingExpanded, setCodingExpanded] = useState(false);
  return (
    <aside className={`side-nav ${collapsed ? "collapsed" : ""}`}>
      <div className="brand"><div><span className="brand-name">QDAT</span><strong>Test Study</strong></div><button className="sidebar-minimize" onClick={onToggle} aria-label={collapsed ? "Expand navigation" : "Minimize navigation"}>{collapsed ? "»" : "«"}</button></div>
      <div className="nav-section-label quick-access-label">Quick access</div>
      <button className="new-project" onClick={onNewProject}><span>+</span><b>New project</b></button>
      <div className="nav-section-label category-label"><span>Import</span></div>
      <div className="sidebar-group">
        <button className="sidebar-group-title" aria-expanded={dataExpanded} onClick={() => setDataExpanded((expanded) => !expanded)}><span className="group-caret">{dataExpanded ? "⌄" : "›"}</span><Icon>▣</Icon>Data</button>
        {dataExpanded && <nav className="primary-nav">
          <NavLink to="/documents"><span>Files</span> <span className="nav-count">{documentCount}</span></NavLink>
          <button className="sidebar-nav-item"><span>File classifications</span></button>
          <button className="sidebar-nav-item"><span>Externals</span></button>
        </nav>}
      </div>
      <div className="nav-section-label category-label"><span>Organize</span></div>
      <div className="sidebar-group">
        <button className="sidebar-group-title" aria-expanded={codingExpanded} onClick={() => setCodingExpanded((expanded) => !expanded)}><span className="group-caret">{codingExpanded ? "⌄" : "›"}</span><Icon>▤</Icon>Coding</button>
        {codingExpanded && <nav className="primary-nav">
          <NavLink to="/codebook"><span>Codes</span> <span className="nav-count">{codeCount}</span></NavLink>
          <NavLink to="/autocode"><span>Autocode</span> {pendingCount > 0 && <span className="nav-count pending-count" title="Suggestions to review">{pendingCount}</span>}</NavLink>
          <button className="sidebar-nav-item"><span>Sentiment</span></button>
          <button className="sidebar-nav-item"><span>Relationships</span></button>
          <button className="sidebar-nav-item"><span>Relationship types</span></button>
        </nav>}
        <div className="sidebar-subsection-title"><Icon>◎</Icon>Cases</div>
        <div className="sidebar-subsection-title"><Icon>▤</Icon>Notes</div>
        <div className="sidebar-subsection-title"><Icon>◌</Icon>Sets</div>
      </div>
      <div className="nav-section-label category-label"><span>Explore</span></div>
      <div className="sidebar-group">
        <NavLink to="/search" className="sidebar-subsection-title"><Icon>⌕</Icon>Queries</NavLink>
        <div className="sidebar-subsection-title"><Icon>▦</Icon>Visualizations</div>
        <div className="sidebar-subsection-title"><Icon>▥</Icon>Reports</div>
      </div>
      <div className="side-footer"><div className="avatar">BW</div><div className="account-copy"><strong>Bitna W.</strong><small>Researcher</small></div><button aria-label="Account options">•••</button></div>
    </aside>
  );
}

function DocumentList({ documents, selected, onSelect, onAdd }) {
  return <section className="list-panel">
    <div className="panel-heading"><div><h2>Files</h2></div><button className="icon-button" aria-label="Add file" onClick={onAdd}>+</button></div>
    <label className="filter-input"><Icon>⌕</Icon><input placeholder="Search project" /><kbd>/</kbd></label>
    <div className="list-items">{documents.map((doc) => <button className={`document-item ${selected === doc.id ? "selected" : ""}`} key={doc.id} onClick={() => onSelect(doc.id)}>
      <span className="file-icon">{fileTypeLabel(doc.filename)}</span><span className="item-copy"><strong>{doc.filename}</strong><small>{doc.sentence_count} sentences · {doc.character_count.toLocaleString()} characters</small></span><span className="item-menu">•••</span>
    </button>)}{documents.length === 0 && <p className="empty-note">No files yet. Use + to add one.</p>}</div>
  </section>;
}

function HomeRibbon({ onImport }) {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState("Home");
  const tabs = ["File", "Home", "Import", "Create", "Explore", "Share", "Modules", "Document"];
  return <div className="home-ribbon">
    <div className="ribbon-tabs"><div className="ribbon-tab-list">{tabs.map((tab) => <button key={tab} className={activeTab === tab ? "active" : ""} onClick={() => setActiveTab(tab)}>{tab}</button>)}</div><div className="ribbon-actions"><button className="ribbon-icon-button" aria-label="Undo">↶</button><button className="ribbon-icon-button" aria-label="Redo">↷</button><span className="divider" /><button className="ribbon-import" onClick={onImport}><Icon>↑</Icon> Import</button><button className="ribbon-share">Share</button></div></div>
    <div className="ribbon-toolbar">
      <div className="ribbon-command-group"><span className="ribbon-label">Project</span><div className="ribbon-command-stack"><button className="ribbon-action"><b>＋</b><span>New</span></button><button className="ribbon-action"><b>▣</b><span>Open project</span></button><button className="ribbon-action"><b>⇧</b><span>Import sources</span></button></div></div>
      <div className="ribbon-command-group"><span className="ribbon-label">Analyze</span><div className="ribbon-command-stack"><button className="ribbon-action"><b>▤</b><span>New code</span></button><button className="ribbon-action" onClick={() => navigate("/search")}><b>⌕</b><span>Find in project</span></button><button className="ribbon-action" onClick={() => navigate("/autocode")}><b>✦</b><span>Autocode</span></button></div></div>
      <div className="ribbon-group context-group"><span className="ribbon-label">Context sensitive</span><small>{activeTab} tools are ready for the current project.</small></div>
      <label className="ribbon-find"><span>⌕</span><input placeholder="Find" /><kbd>Ctrl + F</kbd></label>
    </div>
  </div>;
}

function Overview({ documents, codes }) {
  const references = codes.reduce((sum, code) => sum + code.reference_count, 0);
  return <div className="overview-page"><div className="welcome-row"><div><p className="eyebrow">Project home</p><h1>Test Study</h1></div><div className="view-toggle"><button className="active">▦ List</button><button>▦ Detail</button></div></div>
    <div className="home-layout"><section className="home-detail"><div className="detail-heading"><div><span className="detail-kicker">PROJECT</span><h2>Test Study</h2></div><button className="outline-button">Properties</button></div><div className="progress-card"><div className="progress-header"><span>Project progress</span><strong>38%</strong></div><div className="progress-track"><span /></div><div className="progress-meta"><span>{documents.length} documents imported</span><span>{references} references coded</span><span>2 clusters to review</span></div></div><div className="home-summary-grid"><div><strong>{documents.length}</strong><span>Sources</span></div><div><strong>{codes.length}</strong><span>Codes</span></div><div><strong>{references}</strong><span>References</span></div><div><strong>2</strong><span>Clusters</span></div></div><div className="detail-section"><div className="card-title"><h2>Recent items</h2><button>View all →</button></div>{documents.slice(0, 3).map((doc) => <NavLink to="/documents" className="recent-item" key={doc.id}><span className="file-icon">{fileTypeLabel(doc.filename)}</span><span><strong>{doc.filename}</strong><small>{doc.sentence_count} sentences</small></span><b>›</b></NavLink>)}</div></section>
      <aside className="home-properties"><div className="home-panel-title"><h2>Properties</h2><button>×</button></div><span className="property-type">PROJECT</span><h3>Test Study</h3><p>Created October 18, 2026</p><div className="property-row"><span>Owner</span><strong>Bitna W.</strong></div><div className="property-row"><span>Location</span><strong>Local workspace</strong></div><div className="property-row"><span>Last saved</span><strong>Just now</strong></div><button className="edit-properties">Edit properties</button></aside></div>
  </div>;
}

// Search settings live in App so they survive a trip to a result's document and back.
const INITIAL_SEARCH = { query: "", submitted: null, threshold: 25, limit: null };

function SearchPage({ search, setSearch, openPassage }) {
  const { query, submitted, threshold, limit } = search;
  const update = (changes) => setSearch((current) => ({ ...current, ...changes }));
  const [results, setResults] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!submitted) return;
    const timer = setTimeout(async () => {
      setError("");
      try {
        setResults((await searchSentences(submitted.query, threshold / 100)).results);
      } catch (err) {
        setError(err.message);
      }
    }, 150);
    return () => clearTimeout(timer);
  }, [submitted, threshold]);

  const found = results?.length ?? 0;
  const shownCount = Math.min(limit ?? found, found);

  const runSearch = (event) => {
    if (event.key === "Enter" && query.trim()) update({ submitted: { query }, limit: null });
  };
  const open = (result) => openPassage(result.document_id, result.start_char, result.end_char);

  return <div className="search-page"><p className="eyebrow">Explore your sources</p><h1>Semantic search</h1><p className="subtitle">Find meaning across your project, not just exact words.</p><div className="large-search"><Icon>⌕</Icon><input autoFocus value={query} onChange={(event) => update({ query: event.target.value })} onKeyDown={runSearch} placeholder="Try “barriers to access”" /><kbd>Enter</kbd></div>
    <label className="threshold-control"><span>Minimum similarity <strong>{threshold}%</strong></span><input type="range" min="-100" max="100" value={threshold} onChange={(event) => update({ threshold: Number(event.target.value) })} /></label>
    {found > 0 && <label className="threshold-control"><span>Maximum results <strong>{shownCount} of {found}</strong></span><input type="range" min="1" max={found} value={shownCount} onChange={(event) => update({ limit: Number(event.target.value) >= found ? null : Number(event.target.value) })} /></label>}
    {error && <p className="search-error">{error}</p>}{results && <div className="search-results"><p>Showing {shownCount} of {found} related sentences</p>{results.slice(0, shownCount).map((result) => <div className="result result-link" key={`${result.document_id}-${result.start_char}`} role="link" tabIndex={0} title={`Open ${result.filename} at this passage`} onClick={() => open(result)} onKeyDown={(event) => { if (event.key === "Enter") open(result); }}><strong>“{result.text}”</strong><small>{result.filename} · {Math.round(result.similarity * 100)}% semantic match<span className="result-open">Open in document →</span></small></div>)}{results.length === 0 && <p>No sentences at or above {threshold}% similarity. Lower the minimum or upload more documents.</p>}</div>}</div>;
}

function App() {
  const [selectedDocument, setSelectedDocument] = useState(null);
  const [codes, setCodes] = useState([]);
  const [selectedCode, setSelectedCode] = useState(null);
  const [codeEditor, setCodeEditor] = useState(null); // null, { code: null } to create, or { code } to edit
  const [focusPassage, setFocusPassage] = useState(null);
  const [search, setSearch] = useState(INITIAL_SEARCH);
  const [navCollapsed, setNavCollapsed] = useState(false);
  const [workspaceListWidth, setWorkspaceListWidth] = useState(255);
  const location = useLocation();
  const navigate = useNavigate();
  const [documents, setDocuments] = useState([]);
  const [documentDetail, setDocumentDetail] = useState(null);
  const [status, setStatus] = useState("");
  const fileInput = useRef(null);

  useEffect(() => {
    listDocuments()
      .then((loaded) => {
        setDocuments(loaded);
        setSelectedDocument((current) => current ?? loaded[0]?.id ?? null);
      })
      .catch((err) => setStatus(`Cannot reach the backend: ${err.message}`));
  }, []);

  const reloadCodes = useCallback(async () => {
    const loaded = await listCodes();
    setCodes(loaded);
    setSelectedCode((current) => (loaded.some((code) => code.id === current) ? current : loaded[0]?.id ?? null));
    return loaded;
  }, []);

  useEffect(() => {
    reloadCodes().catch((err) => setStatus(`Cannot reach the backend: ${err.message}`));
  }, [reloadCodes]);

  useEffect(() => {
    if (!selectedDocument) {
      setDocumentDetail(null);
      return;
    }
    getDocument(selectedDocument).then(setDocumentDetail).catch((err) => setStatus(err.message));
  }, [selectedDocument]);

  const handleFiles = async (event) => {
    const files = Array.from(event.target.files);
    event.target.value = "";
    let lastUploaded = null;
    try {
      for (const file of files) {
        setStatus(`Processing ${file.name}...`);
        lastUploaded = await uploadDocument(file);
      }
      setStatus("");
    } catch (err) {
      setStatus(`Upload failed: ${err.message}`);
    }
    setDocuments(await listDocuments());
    if (lastUploaded) {
      setSelectedDocument(lastUploaded.id);
      navigate("/documents");
    }
  };
  // A focused passage belongs to one visit to the Files view: drop it when the
  // user leaves Files, so reopening a document later doesn't re-flash it.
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
  return <div className="app-frame"><input ref={fileInput} type="file" accept=".txt,.md,.pdf,.docx" multiple hidden onChange={handleFiles} /><HomeRibbon onImport={importDocument} /><div className="app-shell"><SideNav documentCount={documents.length} codeCount={codes.length} pendingCount={codes.reduce((sum, code) => sum + code.suggestion_count, 0)} collapsed={navCollapsed} onToggle={() => setNavCollapsed((value) => !value)} onNewProject={() => window.alert("New project creation will be available when project storage is connected.")} /><div className="app-main"><main className="content">{location.pathname === "/" ? <Overview documents={documents} codes={codes} /> : location.pathname === "/search" ? <SearchPage search={search} setSearch={setSearch} openPassage={openPassage} /> : location.pathname === "/autocode" ? <AutocodePage codes={codes} documents={documents} reloadCodes={reloadCodes} openPassage={openPassage} /> : workspace ? <div className="analysis-workspace" style={{ "--workspace-list-width": `${workspaceListWidth}px` }}><div className="workspace-list">{location.pathname === "/documents" ? <DocumentList documents={documents} selected={selectedDocument} onSelect={selectDocument} onAdd={importDocument} /> : <CodeList codes={codes} selectedCode={selectedCode} onSelect={setSelectedCode} onAdd={() => setCodeEditor({ code: null })} />}</div><button className="workspace-resizer" onPointerDown={resizeWorkspaceList} aria-label="Resize files panel" />{location.pathname === "/documents" ? <DocumentReader doc={documentDetail} focusPassage={focusPassage} reloadCodes={reloadCodes} /> : <CodeReferences code={activeCode} codes={codes} onOpenPassage={openPassage} />}<CodeInspector code={activeCode} codes={codes} onEdit={() => setCodeEditor({ code: activeCode })} onDeleted={reloadCodes} onOpenPassage={openPassage} /></div> : <Overview documents={documents} codes={codes} />}</main>{codeEditor && <CodeEditor code={codeEditor.code} codes={codes} onSaved={codeSaved} onCancel={() => setCodeEditor(null)} />}<footer className="status-bar"><span><i className="online-dot" /> {status || "All changes saved"}</span><span>QDAT local workspace · v0.1.0</span></footer></div></div></div>;
}

export default App;

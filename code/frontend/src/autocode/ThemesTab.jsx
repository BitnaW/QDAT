import { useState } from "react";
import { Link } from "react-router-dom";
import { acceptTheme, discoverThemes } from "../api";

const percent = (score) => `${Math.round(score * 100)}%`;
const memberKey = (member) => `${member.document_id}:${member.start_char}:${member.end_char}`;
const titleCase = (word) => word.replace(/\b\w/g, (letter) => letter.toUpperCase());
const defaultName = (theme) => (theme.keywords.length ? theme.keywords.map(titleCase).join(" / ") : theme.label);

// One theme: exemplars, an expandable member list, and a form to turn it into a code.
function ThemeCard({ theme, reloadCodes, openPassage, onDismiss }) {
  const [expanded, setExpanded] = useState(false);
  const [unchecked, setUnchecked] = useState(new Set());
  const [form, setForm] = useState(null); // { name, description, color, colorTouched }
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [created, setCreated] = useState(null); // { name, count }

  if (created) {
    return <div className="theme-card theme-created">
      <p>Created code “{created.name}” with {created.count} {created.count === 1 ? "suggestion" : "suggestions"} to review.</p>
      <Link to="/autocode?tab=suggest">Review suggestions →</Link>
    </div>;
  }

  const checkedMembers = theme.members.filter((member) => !unchecked.has(memberKey(member)));
  const toggleMember = (member) => setUnchecked((current) => {
    const next = new Set(current);
    const key = memberKey(member);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    return next;
  });

  const submit = async (event) => {
    event.preventDefault();
    if (!form.name.trim()) {
      setError("Name is required.");
      return;
    }
    if (checkedMembers.length === 0) {
      setError("Check at least one sentence to include.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      const response = await acceptTheme({
        name: form.name.trim(),
        description: form.description.trim() || null,
        color: form.colorTouched ? form.color : null,
        members: checkedMembers.map(({ document_id, start_char, end_char, similarity }) => ({ document_id, start_char, end_char, similarity })),
      });
      setCreated({ name: response.code.name, count: response.suggestions_created });
      await reloadCodes();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  return <div className="theme-card">
    <div className="theme-card-header">
      <div><h3>{theme.label}</h3><small>{theme.size} {theme.size === 1 ? "sentence" : "sentences"}</small></div>
      <button className="btn-link" onClick={onDismiss}>Dismiss</button>
    </div>
    <div className="theme-exemplars">
      {theme.exemplars.map((member) => <div className="theme-exemplar" key={memberKey(member)}><q>{member.text}</q><small>{member.filename}</small></div>)}
    </div>
    <button className="btn-link theme-expand" aria-expanded={expanded} onClick={() => setExpanded((value) => !value)}>
      {expanded ? "Hide sentences" : `Show all ${theme.size} sentences`}
    </button>
    {expanded && <div className="theme-members">
      {theme.members.map((member) => <label className="theme-member" key={memberKey(member)}>
        <input type="checkbox" checked={!unchecked.has(memberKey(member))} onChange={() => toggleMember(member)} />
        <span className="suggestion-copy"><q>{member.text}</q><small>{member.filename} · {percent(member.similarity)} match</small></span>
        <button type="button" className="btn-link" onClick={(event) => { event.preventDefault(); openPassage(member.document_id, member.start_char, member.end_char); }}>View in document</button>
      </label>)}
    </div>}
    {form
      ? <form className="theme-form" onSubmit={submit}>
        <label className="form-field"><span>Name</span><input autoFocus required maxLength={120} value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></label>
        <label className="form-field"><span>Definition</span><textarea rows={3} value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} /><small>Autocoding uses this to find more matches.</small></label>
        <label className="form-field"><span>Color</span><input type="color" value={form.color} onChange={(event) => setForm({ ...form, color: event.target.value, colorTouched: true })} /></label>
        <p className="theme-form-note">{checkedMembers.length} of {theme.size} sentences will become suggestions.</p>
        {error && <p className="form-error" role="alert">{error}</p>}
        <div className="form-actions">
          <button type="button" className="btn-quiet" onClick={() => { setForm(null); setError(""); }}>Cancel</button>
          <button type="submit" className="btn-accept" disabled={saving}>{saving ? "Creating..." : "Create code"}</button>
        </div>
      </form>
      : <button className="btn-accept theme-create" onClick={() => setForm({ name: defaultName(theme), description: "", color: "#2f7f78", colorTouched: false })}>Create code from this theme</button>}
  </div>;
}

// "Discover themes": cluster sentences into themes and turn good ones into codes.
export default function ThemesTab({ documents, reloadCodes, openPassage }) {
  const [skippedDocuments, setSkippedDocuments] = useState(new Set());
  const [similarity, setSimilarity] = useState(35);
  const [fixedCount, setFixedCount] = useState(false);
  const [themeCount, setThemeCount] = useState(5);
  const [minClusterSize, setMinClusterSize] = useState(3);
  const [minWords, setMinWords] = useState(4);
  const [excludeCoded, setExcludeCoded] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [runId, setRunId] = useState(0); // remounts cards after each run
  const [dismissed, setDismissed] = useState(new Set());

  if (documents.length === 0) {
    return <div className="autocode-empty"><p>Upload documents first.</p><Link to="/documents">Go to documents →</Link></div>;
  }

  const selectedDocuments = documents.filter((doc) => !skippedDocuments.has(doc.id));
  const toggleDocument = (id) => setSkippedDocuments((current) => {
    const next = new Set(current);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    return next;
  });

  const run = async () => {
    setRunning(true);
    setError("");
    try {
      const response = await discoverThemes({
        documentIds: selectedDocuments.length === documents.length ? null : selectedDocuments.map((doc) => doc.id),
        similarityThreshold: fixedCount ? undefined : similarity / 100,
        nClusters: fixedCount ? themeCount : undefined,
        minClusterSize,
        minWords,
        excludeCoded,
      });
      setResult(response);
      setDismissed(new Set());
      setRunId((id) => id + 1);
    } catch (err) {
      setError(err.message);
    } finally {
      setRunning(false);
    }
  };

  const visibleThemes = result?.themes.filter((theme) => !dismissed.has(theme.id)) ?? [];
  const clampInt = (value, min, max) => Math.min(max, Math.max(min, Math.round(Number(value)) || min));

  return <div className="autocode-layout">
    <section className="autocode-setup">
      <h2>Setup</h2>
      <fieldset>
        <legend>Documents</legend>
        {documents.map((doc) => <label className="check-row" key={doc.id}>
          <input type="checkbox" checked={!skippedDocuments.has(doc.id)} onChange={() => toggleDocument(doc.id)} />
          <span className="check-copy">{doc.filename}</span>
        </label>)}
      </fieldset>
      <fieldset>
        <legend>Number of themes</legend>
        <label className="check-row"><input type="radio" name="theme-count" checked={!fixedCount} onChange={() => setFixedCount(false)} /><span className="check-copy">Automatic</span></label>
        <label className="check-row"><input type="radio" name="theme-count" checked={fixedCount} onChange={() => setFixedCount(true)} /><span className="check-copy">Fixed</span>
          <input className="inline-number" type="number" min="2" max="50" value={themeCount} disabled={!fixedCount} aria-label="Number of themes" onChange={(event) => setThemeCount(clampInt(event.target.value, 2, 50))} /></label>
      </fieldset>
      <label className={`threshold-control ${fixedCount ? "disabled" : ""}`}><span>Group similarity <strong>{similarity}%</strong></span><input type="range" min="30" max="90" value={similarity} disabled={fixedCount} onChange={(event) => setSimilarity(Number(event.target.value))} /><small>Higher makes more, tighter groups.</small></label>
      <label className="number-control"><span>Smallest group</span><input type="number" min="2" value={minClusterSize} onChange={(event) => setMinClusterSize(clampInt(event.target.value, 2, 1000))} /></label>
      <label className="number-control"><span>Ignore sentences shorter than</span><span className="number-with-unit"><input type="number" min="1" value={minWords} onChange={(event) => setMinWords(clampInt(event.target.value, 1, 100))} /> words</span></label>
      <label className="check-row skip-coded"><input type="checkbox" checked={excludeCoded} onChange={(event) => setExcludeCoded(event.target.checked)} /><span className="check-copy">Skip sentences that are already coded</span></label>
      <button className="btn-accept run-button" onClick={run} disabled={running || selectedDocuments.length === 0}>{running ? "Grouping sentences..." : "Find themes"}</button>
    </section>

    <section className="autocode-review">
      <div className="review-heading"><h2>Themes</h2></div>
      {error && <p className="form-error" role="alert">{error}</p>}
      {!result && !error && <p className="empty-note">Choose documents and find themes to see groups of similar sentences.</p>}
      {result && <p className="run-summary theme-summary">Found {result.themes.length} {result.themes.length === 1 ? "theme" : "themes"} in {result.sentence_count} sentences. {result.unclustered_count} {result.unclustered_count === 1 ? "sentence" : "sentences"} did not fit a theme.</p>}
      {visibleThemes.map((theme) => <ThemeCard
        key={`${runId}-${theme.id}`}
        theme={theme}
        reloadCodes={reloadCodes}
        openPassage={openPassage}
        onDismiss={() => setDismissed((current) => new Set(current).add(theme.id))}
      />)}
    </section>
  </div>;
}

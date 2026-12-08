import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { bulkAnnotations, listAnnotations, rejectAnnotation, runDeductiveAutocode, updateAnnotation } from "../api";

const percent = (score) => `${Math.round(score * 100)}%`;

// Toggles one id in a Set held in state.
const toggled = (set, id) => {
  const next = new Set(set);
  if (next.has(id)) next.delete(id);
  else next.add(id);
  return next;
};

// "Suggest from codebook": run deductive autocoding, then review pending suggestions.
export default function SuggestTab({ codes, documents, reloadCodes, openPassage }) {
  // Unchecked ids are stored, so new codes and documents start out checked.
  const [skippedCodes, setSkippedCodes] = useState(new Set());
  const [skippedDocuments, setSkippedDocuments] = useState(new Set());
  const [strictness, setStrictness] = useState(40);
  const [maxPerCode, setMaxPerCode] = useState(25);
  const [running, setRunning] = useState(false);
  const [summary, setSummary] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState([]);
  const [busy, setBusy] = useState(new Set()); // annotation ids or "group:<code id>"
  const [collapsed, setCollapsed] = useState(new Set());

  const loadPending = useCallback(async () => {
    try {
      setPending(await listAnnotations({ status: "suggested" }));
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    loadPending();
  }, [loadPending]);

  const selectedCodes = codes.filter((code) => !skippedCodes.has(code.id));
  const selectedDocuments = documents.filter((doc) => !skippedDocuments.has(doc.id));

  const groups = useMemo(() => {
    const byCode = new Map();
    for (const annotation of pending) {
      if (!byCode.has(annotation.code_id)) byCode.set(annotation.code_id, []);
      byCode.get(annotation.code_id).push(annotation);
    }
    return codes
      .filter((code) => byCode.has(code.id))
      .map((code) => ({
        code,
        items: byCode.get(code.id).sort((a, b) => b.confidence_score - a.confidence_score),
      }));
  }, [codes, pending]);

  const run = async () => {
    setRunning(true);
    setError("");
    setSummary("");
    try {
      const response = await runDeductiveAutocode({
        codeIds: selectedCodes.length === codes.length ? null : selectedCodes.map((code) => code.id),
        documentIds: selectedDocuments.length === documents.length ? null : selectedDocuments.map((doc) => doc.id),
        threshold: strictness / 100,
        topKPerCode: maxPerCode,
      });
      const total = response.results.reduce((sum, result) => sum + result.suggestion_count, 0);
      const codeCount = response.results.length;
      setSummary(`Found ${total} ${total === 1 ? "suggestion" : "suggestions"} for ${codeCount} ${codeCount === 1 ? "code" : "codes"}.`);
      await loadPending();
      await reloadCodes();
    } catch (err) {
      setError(err.message);
    } finally {
      setRunning(false);
    }
  };

  // Runs a review action, then drops the finished rows and refreshes code counts.
  const review = async (key, ids, action) => {
    setBusy((current) => new Set(current).add(key));
    setError("");
    try {
      await action();
      const done = new Set(ids);
      setPending((current) => current.filter((annotation) => !done.has(annotation.id)));
      await reloadCodes();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy((current) => {
        const next = new Set(current);
        next.delete(key);
        return next;
      });
    }
  };

  if (codes.length === 0) {
    return <div className="autocode-empty"><p>Create codes with definitions first.</p><Link to="/codebook">Go to the codebook →</Link></div>;
  }
  if (documents.length === 0) {
    return <div className="autocode-empty"><p>Upload documents first.</p><Link to="/documents">Go to documents →</Link></div>;
  }

  return <div className="autocode-layout">
    <section className="autocode-setup">
      <h2>Setup</h2>
      <fieldset>
        <legend>Codes</legend>
        {codes.map((code) => <label className="check-row" key={code.id}>
          <input type="checkbox" checked={!skippedCodes.has(code.id)} onChange={() => setSkippedCodes((current) => toggled(current, code.id))} />
          <span className="code-swatch" style={{ "--code-color": code.color }} />
          <span className="check-copy">{code.name}{!code.description && <small>No definition: matches use the name only. <Link to="/codebook">Add one</Link></small>}</span>
        </label>)}
      </fieldset>
      <fieldset>
        <legend>Documents</legend>
        {documents.map((doc) => <label className="check-row" key={doc.id}>
          <input type="checkbox" checked={!skippedDocuments.has(doc.id)} onChange={() => setSkippedDocuments((current) => toggled(current, doc.id))} />
          <span className="check-copy">{doc.filename}</span>
        </label>)}
      </fieldset>
      <label className="threshold-control"><span>Match strictness <strong>{strictness}%</strong></span><input type="range" min="0" max="100" value={strictness} onChange={(event) => setStrictness(Number(event.target.value))} /><small>Higher means fewer, closer matches.</small></label>
      <label className="number-control"><span>Max suggestions per code</span><input type="number" min="1" max="500" value={maxPerCode} onChange={(event) => setMaxPerCode(Math.min(500, Math.max(1, Number(event.target.value) || 1)))} /></label>
      <button className="btn-accept run-button" onClick={run} disabled={running || selectedCodes.length === 0 || selectedDocuments.length === 0}>{running ? "Finding matches..." : "Run"}</button>
    </section>

    <section className="autocode-review">
      <div className="review-heading"><h2>Suggestions to review</h2>{summary && <p className="run-summary">{summary}</p>}</div>
      {error && <p className="form-error" role="alert">{error}</p>}
      {groups.length === 0 && <p className="empty-note">No suggestions waiting for review. Choose codes and run autocoding.</p>}
      {groups.map(({ code, items }) => {
        const groupKey = `group:${code.id}`;
        const groupBusy = busy.has(groupKey);
        const ids = items.map((item) => item.id);
        const open = !collapsed.has(code.id);
        return <div className="suggestion-group" key={code.id}>
          <div className="suggestion-group-header">
            <button className="group-toggle" aria-expanded={open} onClick={() => setCollapsed((current) => toggled(current, code.id))}>
              <span className="group-caret">{open ? "⌄" : "›"}</span>
              <span className="code-swatch" style={{ "--code-color": code.color }} />
              <strong>{code.name}</strong><span className="group-count">{items.length}</span>
            </button>
            <button className="btn-accept" disabled={groupBusy} onClick={() => review(groupKey, ids, () => bulkAnnotations(ids, "accept"))}>Accept all</button>
            <button className="btn-quiet" disabled={groupBusy} onClick={() => review(groupKey, ids, () => bulkAnnotations(ids, "reject"))}>Reject all</button>
          </div>
          {open && items.map((item) => {
            const rowBusy = groupBusy || busy.has(item.id);
            return <div className="suggestion-row" key={item.id}>
              <div className="suggestion-copy"><q>{item.selected_text}</q><small>{item.filename} · {percent(item.confidence_score)} match</small></div>
              <div className="suggestion-actions">
                <button className="btn-accept" disabled={rowBusy} onClick={() => review(item.id, [item.id], () => updateAnnotation(item.id, { is_verified: true }))}>Accept</button>
                <button className="btn-quiet" disabled={rowBusy} onClick={() => review(item.id, [item.id], () => rejectAnnotation(item.id))}>Reject</button>
                <button className="btn-link" onClick={() => openPassage(item.document_id, item.start_char, item.end_char)}>View in document</button>
              </div>
            </div>;
          })}
        </div>;
      })}
    </section>
  </div>;
}

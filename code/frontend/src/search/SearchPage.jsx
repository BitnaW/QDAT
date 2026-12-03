import { useCallback, useEffect, useMemo, useState } from "react";
import { createAnnotation, listAnnotations, searchSentences, updateAnnotation } from "../api";
import { flattenCodeTree } from "../coding/codeTree";

// Search settings live in App so they survive a trip to a result's document and back.
export const INITIAL_SEARCH = { query: "", submitted: null, threshold: 25, limit: null, codeId: null };

const NEW_CODE = "__new__";
const spanKey = (documentId, startChar, endChar) => `${documentId}:${startChar}:${endChar}`;

export default function SearchPage({ search, setSearch, openPassage, codes, reloadCodes, onNewCode }) {
  const { query, submitted, threshold, limit } = search;
  const update = (changes) => setSearch((current) => ({ ...current, ...changes }));
  const [results, setResults] = useState(null);
  const [error, setError] = useState("");
  const [coded, setCoded] = useState(new Map()); // span key -> annotation on the chosen code
  const [busy, setBusy] = useState(new Set()); // span keys being added
  const [notice, setNotice] = useState("");

  const codeRows = useMemo(() => flattenCodeTree(codes), [codes]);
  const codeId = codes.some((code) => code.id === search.codeId) ? search.codeId : codeRows[0]?.code.id ?? null;
  const codeName = codes.find((code) => code.id === codeId)?.name;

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

  // Which spans already carry the chosen code (accepted or suggested).
  const loadCoded = useCallback(async () => {
    if (!codeId) {
      setCoded(new Map());
      return;
    }
    const annotations = await listAnnotations({ codeId });
    setCoded(new Map(annotations.map((a) => [spanKey(a.document_id, a.start_char, a.end_char), a])));
  }, [codeId]);

  useEffect(() => {
    setNotice("");
    loadCoded().catch((err) => setError(err.message));
  }, [loadCoded]);

  const found = results?.length ?? 0;
  const shownCount = Math.min(limit ?? found, found);
  const shown = results?.slice(0, shownCount) ?? [];
  const isCoded = (result) => coded.get(spanKey(result.document_id, result.start_char, result.end_char))?.status === "accepted";
  const uncodedShown = shown.filter((result) => !isCoded(result));

  const runSearch = (event) => {
    if (event.key === "Enter" && query.trim()) update({ submitted: { query }, limit: null });
  };
  const open = (result) => openPassage(result.document_id, result.start_char, result.end_char);

  // Codes each result; a matching Autocode suggestion is accepted instead of duplicated.
  const addToCode = async (items) => {
    if (!codeId || items.length === 0) return;
    const keys = items.map((r) => spanKey(r.document_id, r.start_char, r.end_char));
    setBusy((current) => new Set([...current, ...keys]));
    setError("");
    setNotice("");
    let added = 0;
    try {
      for (const [index, result] of items.entries()) {
        const existing = coded.get(keys[index]);
        if (existing?.status === "accepted") continue;
        if (existing) await updateAnnotation(existing.id, { is_verified: true });
        else await createAnnotation({ document_id: result.document_id, code_id: codeId, start_char: result.start_char, end_char: result.end_char });
        added += 1;
      }
      setNotice(`Added ${added} ${added === 1 ? "passage" : "passages"} to ${codeName}.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy((current) => new Set([...current].filter((key) => !keys.includes(key))));
      await loadCoded().catch((err) => setError(err.message));
      await reloadCodes?.().catch(() => {});
    }
  };

  const chooseCode = (event) => {
    if (event.target.value === NEW_CODE) onNewCode();
    else update({ codeId: event.target.value });
  };

  return <div className="search-page"><p className="eyebrow">Explore your sources</p><h1>Semantic search</h1><p className="subtitle">Find meaning across your project, not just exact words.</p><div className="large-search"><span className="icon" aria-hidden="true">⌕</span><input autoFocus value={query} onChange={(event) => update({ query: event.target.value })} onKeyDown={runSearch} placeholder="Try “barriers to access”" /><kbd>Enter</kbd></div>
    <label className="threshold-control"><span>Minimum similarity <strong>{threshold}%</strong></span><input type="range" min="-100" max="100" value={threshold} onChange={(event) => update({ threshold: Number(event.target.value) })} /></label>
    {found > 0 && <label className="threshold-control"><span>Maximum results <strong>{shownCount} of {found}</strong></span><input type="range" min="1" max={found} value={shownCount} onChange={(event) => update({ limit: Number(event.target.value) >= found ? null : Number(event.target.value) })} /></label>}
    {error && <p className="search-error">{error}</p>}
    {results && <div className="search-results">
      {found > 0 && <div className="search-code-bar">
        <label>Code results as <select value={codeId ?? ""} onChange={chooseCode}>
          {codeRows.length === 0 && <option value="" disabled>No codes yet</option>}
          {codeRows.map(({ code, depth }) => <option key={code.id} value={code.id}>{`${"  ".repeat(depth)}${code.name}`}</option>)}
          <option value={NEW_CODE}>+ New code…</option>
        </select></label>
        <button className="accept-button" disabled={!codeId || uncodedShown.length === 0 || busy.size > 0} onClick={() => addToCode(uncodedShown)}>{uncodedShown.length === 0 ? "All shown are coded" : `Add all shown (${uncodedShown.length})`}</button>
        {notice && <span className="search-code-notice">{notice}</span>}
      </div>}
      <p>Showing {shownCount} of {found} related sentences</p>
      {shown.map((result) => {
        const key = spanKey(result.document_id, result.start_char, result.end_char);
        return <div className="result result-link" key={key} role="link" tabIndex={0} title={`Open ${result.filename} at this passage`} onClick={() => open(result)} onKeyDown={(event) => { if (event.key === "Enter" && event.target === event.currentTarget) open(result); }}>
          <strong>“{result.text}”</strong>
          <small>{result.filename} · {Math.round(result.similarity * 100)}% semantic match<span className="result-actions">
            {isCoded(result)
              ? <span className="result-coded" title={`Coded as ${codeName}`}>✓ Coded</span>
              : codeId && <button className="quiet-button" disabled={busy.has(key)} onClick={(event) => { event.stopPropagation(); addToCode([result]); }}>{busy.has(key) ? "Adding…" : "Add to code"}</button>}
            <span className="result-open">Open in document →</span>
          </span></small>
        </div>;
      })}
      {results.length === 0 && <p>No sentences at or above {threshold}% similarity. Lower the minimum or upload more documents.</p>}
    </div>}
  </div>;
}

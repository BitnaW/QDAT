import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { createAnnotation, deleteAnnotation, getDocumentSummary, listAnnotations, rejectAnnotation, updateAnnotation } from "../api";
import { flattenCodeTree } from "../coding/codeTree";
import { coverageOf } from "./coverage";
import { fileTypeLabel } from "./fileType";
import { buildSegments } from "./segments";

const FOCUS_ID = "__focus__";
const FLASH_MS = 2000;
const NEW_CODE = "__new__";

// Character offset in the document of a point in a selection, using the
// data-start of the segment element that holds it. Null if it is not in the text.
function textOffset(container, node, offset) {
  if (node.nodeType === Node.TEXT_NODE) {
    const start = node.parentElement?.dataset.start;
    return start === undefined ? null : Number(start) + offset;
  }
  if (node === container) {
    const child = container.childNodes[offset];
    if (child?.dataset?.start !== undefined) return Number(child.dataset.start);
    const last = container.childNodes[offset - 1];
    return last?.dataset?.start !== undefined ? Number(last.dataset.start) + last.textContent.length : null;
  }
  const start = node.dataset?.start;
  if (start === undefined) return null;
  return Number(start) + (offset === 0 ? 0 : node.textContent.length);
}

function describe(annotation) {
  return annotation.status === "accepted"
    ? `${annotation.code_name} (accepted)`
    : `${annotation.code_name} (suggested ${Math.round(annotation.confidence_score * 100)}%)`;
}

// Coding stripes: one bar per coded passage beside the text, in lanes so
// overlapping passages sit side by side. Positions come from the rendered
// segments, so they follow line wrapping.
function layoutStripes(container, annotations) {
  if (!container) return [];
  const box = container.getBoundingClientRect();
  const elements = [...container.querySelectorAll(":scope > [data-start]")].map((el) => [Number(el.dataset.start), el]);
  const placed = [];
  for (const annotation of annotations) {
    let top = Infinity;
    let bottom = -Infinity;
    for (const [start, el] of elements) {
      if (start < annotation.start_char || start >= annotation.end_char) continue;
      const rect = el.getBoundingClientRect();
      top = Math.min(top, rect.top - box.top);
      bottom = Math.max(bottom, rect.bottom - box.top);
    }
    if (top < bottom) placed.push({ annotation, top, height: bottom - top });
  }
  placed.sort((a, b) => a.top - b.top || b.height - a.height);
  const laneEnds = [];
  for (const stripe of placed) {
    let lane = laneEnds.findIndex((end) => end <= stripe.top);
    if (lane === -1) lane = laneEnds.length;
    laneEnds[lane] = stripe.top + stripe.height + 2;
    stripe.lane = lane;
  }
  return placed;
}

// One row per code with accepted passages, for the summary bars.
function rankedCodes(annotations, codes) {
  const rows = new Map();
  for (const a of annotations) {
    if (a.status !== "accepted") continue;
    const row = rows.get(a.code_id) ?? { id: a.code_id, name: a.code_name, color: a.code_color, count: 0 };
    row.count += 1;
    rows.set(a.code_id, row);
  }
  const order = (id) => codes.findIndex((code) => code.id === id);
  return [...rows.values()].sort((x, y) => y.count - x.count || order(x.id) - order(y.id));
}

// Right pane of /documents: the codebook. With text selected, clicking a code applies it.
function DocumentCodesPanel({ codes, annotations, selection, busy, onApply, onNewCode, onJump, panelRef }) {
  const [filter, setFilter] = useState("");
  const counts = new Map();
  for (const annotation of annotations) {
    if (annotation.status !== "accepted") continue;
    counts.set(annotation.code_id, (counts.get(annotation.code_id) ?? 0) + 1);
  }
  const needle = filter.trim().toLowerCase();
  const rows = flattenCodeTree(codes).filter(({ code }) => code.name.toLowerCase().includes(needle));
  return <aside className="inspector document-codes" ref={panelRef} aria-label="Codes">
    <div className="inspector-heading"><span>Codes</span><button className="icon-button add-button" aria-label="New code" title={selection ? "New code for the selected text" : "New code"} onClick={() => onNewCode(selection)}>+</button></div>
    <div className="inspector-content">
      <p className={`codes-hint ${selection ? "active" : ""}`}>{selection ? "Click a code to apply it to the selected text." : "Select text in the document, then click a code to apply it."}</p>
      <label className="filter-input"><span className="icon" aria-hidden="true">⌕</span><input placeholder="Filter codes" value={filter} onChange={(event) => setFilter(event.target.value)} aria-label="Filter codes" /></label>
      <div className="code-items">
        {rows.map(({ code, depth }) => {
          const count = counts.get(code.id) ?? 0;
          return <button
            key={code.id}
            className={`code-item ${selection ? "can-apply" : ""}`}
            style={{ paddingLeft: `${7 + 14 * depth}px` }}
            disabled={busy}
            title={selection ? `Code the selection as ${code.name}` : count ? `Go to ${code.name} in this document` : code.name}
            onClick={() => (selection ? onApply(code.id) : count && onJump(code.id))}
          >
            <span className="code-swatch" style={{ "--code-color": code.color }} />
            <span className="item-copy"><strong>{code.name}</strong><small>{count ? `${count} in this document` : "Not used here"}</small></span>
          </button>;
        })}
        {codes.length === 0 && <p className="empty-note">No codes yet. Use + to add one.</p>}
        {codes.length > 0 && rows.length === 0 && <p className="empty-note">No codes match “{filter}”.</p>}
      </div>
    </div>
  </aside>;
}

// Middle and right panes of /documents: the document text with its codes
// highlighted and striped, and the codebook for coding.
// focusPassage ({ documentId, startChar, endChar }) scrolls to and flashes a passage.
export default function DocumentReader({ doc, codes = [], focusPassage, reloadCodes, onNewCode }) {
  const [annotations, setAnnotations] = useState([]);
  const [summary, setSummary] = useState(null); // null while loading, then a list of sentences
  const [showSummary, setShowSummary] = useState(true);
  const [showAllCodes, setShowAllCodes] = useState(false);
  const [selection, setSelection] = useState(null); // { start, end, top, left } of text picked to code
  const [selectionCode, setSelectionCode] = useState("");
  const [showSuggestions, setShowSuggestions] = useState(true);
  const [popover, setPopover] = useState(null); // { start, top, left }
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState("");
  const [flashing, setFlashing] = useState(false);
  const [stripes, setStripes] = useState([]);
  const textRef = useRef(null);
  const pageRef = useRef(null);
  const popoverRef = useRef(null);
  const panelRef = useRef(null);
  const docId = doc?.id;

  const loadAnnotations = useCallback(async () => {
    if (!docId) return;
    try {
      setAnnotations(await listAnnotations({ documentId: docId }));
      setError("");
    } catch (err) {
      setError(err.message);
    }
  }, [docId]);

  useEffect(() => {
    setAnnotations([]);
    setPopover(null);
    setSelection(null);
    loadAnnotations();
  }, [loadAnnotations]);

  // Codes were added, renamed, merged or recolored: refresh names and colors.
  useEffect(() => {
    loadAnnotations();
  }, [codes, loadAnnotations]);

  useEffect(() => {
    setSummary(null);
    if (!docId) return undefined;
    let cancelled = false;
    getDocumentSummary(docId)
      .then((loaded) => !cancelled && setSummary(loaded.sentences))
      .catch(() => !cancelled && setSummary([]));
    return () => {
      cancelled = true;
    };
  }, [docId]);

  const codeRows = useMemo(() => flattenCodeTree(codes), [codes]);
  const chosenCode = codes.some((code) => code.id === selectionCode) ? selectionCode : codeRows[0]?.code.id ?? "";

  const focus = focusPassage && focusPassage.documentId === docId ? focusPassage : null;

  const visible = useMemo(
    () => (showSuggestions ? annotations : annotations.filter((a) => a.status === "accepted")),
    [annotations, showSuggestions],
  );
  const textLength = doc?.text.length ?? 0;
  const segments = useMemo(() => {
    const items = focus
      ? [...visible, { id: FOCUS_ID, start_char: focus.startChar, end_char: focus.endChar }]
      : visible;
    return buildSegments(textLength, items);
  }, [textLength, visible, focus]);

  // A newly opened document starts at the top of the reader pane (declared before the focus effect so a jump still wins).
  useEffect(() => { if (pageRef.current) pageRef.current.scrollTop = 0; }, [doc?.id]);

  // Scroll to and flash the focused passage once its text is on screen.
  useEffect(() => {
    if (!focus || !textRef.current) return undefined;
    const target = textRef.current.querySelector(`[data-start="${Math.max(0, focus.startChar)}"]`);
    target?.scrollIntoView({ block: "center" });
    setFlashing(true);
    const timer = setTimeout(() => setFlashing(false), FLASH_MS);
    return () => clearTimeout(timer);
    // Only re-run when a new passage is requested or another document opens.
  }, [focus, docId]);

  // Close the popover on Escape or a click outside it.
  useEffect(() => {
    if (!popover) return undefined;
    const onKey = (event) => event.key === "Escape" && setPopover(null);
    const onDown = (event) => {
      if (popoverRef.current?.contains(event.target) || event.target.closest?.("mark[data-start]")) return;
      setPopover(null);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onDown);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onDown);
    };
  }, [popover]);

  // Lay out the coding stripes after every render that can move the text.
  const striped = useMemo(() => visible.filter((a) => a.status === "accepted" || showSuggestions), [visible, showSuggestions]);
  useLayoutEffect(() => {
    const update = () => setStripes(layoutStripes(textRef.current, striped));
    update();
    if (!textRef.current || typeof ResizeObserver === "undefined") return undefined;
    const observer = new ResizeObserver(update);
    observer.observe(textRef.current);
    return () => observer.disconnect();
  }, [striped, segments, docId]);

  // Close the "code this selection" box on Escape or a click outside it.
  useEffect(() => {
    if (!selection) return undefined;
    const onKey = (event) => event.key === "Escape" && setSelection(null);
    const onDown = (event) => {
      if (popoverRef.current?.contains(event.target) || panelRef.current?.contains(event.target)) return;
      setSelection(null);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onDown);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onDown);
    };
  }, [selection]);

  const panel = (extra) => <DocumentCodesPanel codes={codes} annotations={annotations} selection={selection} busy={busyId === "selection"} panelRef={panelRef} {...extra} />;

  if (!doc) {
    return <><section className="reader" />
      {panel({ onApply: () => {}, onNewCode: () => onNewCode?.(null), onJump: () => {} })}</>;
  }

  const codedCount = annotations.filter((a) => a.status === "accepted").length;
  const suggestionCount = annotations.length - codedCount;
  // Codes with accepted passages, most used first, ties in codebook order.
  const summaryCodes = rankedCodes(annotations, codes);

  const openPopover = (event, segment) => {
    if (window.getSelection() && !window.getSelection().isCollapsed) return; // text is being selected to code
    const container = textRef.current.getBoundingClientRect();
    const rect = event.currentTarget.getBoundingClientRect();
    setPopover({
      start: segment.start,
      top: rect.bottom - container.top + 4,
      left: Math.max(0, Math.min(rect.left - container.left, container.width - 280)),
    });
  };

  const act = async (annotation, action) => {
    setBusyId(annotation.id);
    setError("");
    try {
      if (action === "accept") await updateAnnotation(annotation.id, { is_verified: true });
      else if (action === "reject") await rejectAnnotation(annotation.id);
      else await deleteAnnotation(annotation.id);
      setPopover(null);
      await loadAnnotations();
      await reloadCodes?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyId(null);
    }
  };

  // After the mouse is released over the text, offer to code what was selected.
  const pickSelection = () => {
    const picked = window.getSelection();
    const container = textRef.current;
    if (!picked || picked.isCollapsed || picked.rangeCount === 0 || !container) return;
    const range = picked.getRangeAt(0);
    if (!container.contains(range.commonAncestorContainer) || popoverRef.current?.contains(range.commonAncestorContainer)) return;
    let start = textOffset(container, range.startContainer, range.startOffset);
    let end = textOffset(container, range.endContainer, range.endOffset);
    if (start === null || end === null) return;
    // Leave out spaces and line breaks at either end.
    while (start < end && /\s/.test(doc.text[start])) start += 1;
    while (end > start && /\s/.test(doc.text[end - 1])) end -= 1;
    if (end <= start) return;
    const box = container.getBoundingClientRect();
    const rect = range.getBoundingClientRect();
    setPopover(null);
    setSelection({
      start,
      end,
      top: rect.bottom - box.top + 4,
      left: Math.max(0, Math.min(rect.left - box.left, box.width - 280)),
    });
  };

  const codeSelection = async (codeId = chosenCode) => {
    if (!selection || !codeId) return;
    setBusyId("selection");
    setError("");
    try {
      await createAnnotation({ document_id: doc.id, code_id: codeId, start_char: selection.start, end_char: selection.end });
      setSelection(null);
      window.getSelection()?.removeAllRanges();
      await loadAnnotations();
      await reloadCodes?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyId(null);
    }
  };

  // The new code is applied to the selected text once it is saved.
  const newCodeForSelection = (picked) => {
    setSelection(null);
    onNewCode?.(picked ? { documentId: doc.id, startChar: picked.start, endChar: picked.end } : null);
  };

  const jumpToCode = (codeId) => {
    const first = annotations.find((a) => a.code_id === codeId && a.status === "accepted");
    textRef.current?.querySelector(`[data-start="${first?.start_char}"]`)?.scrollIntoView({ block: "center", behavior: "smooth" });
  };

  const chooseSelectionCode = (event) => {
    if (event.target.value === NEW_CODE) {
      newCodeForSelection(selection);
    } else setSelectionCode(event.target.value);
  };

  const popoverSegment = popover && segments.find((segment) => segment.start === popover.start);
  const popoverItems = popoverSegment?.annotations.filter((a) => a.id !== FOCUS_ID) ?? [];

  const laneCount = stripes.reduce((most, stripe) => Math.max(most, stripe.lane + 1), 0);

  return <><section className="reader">
    <div className="reader-toolbar">
      <div><strong>{doc.filename}</strong><small>{codedCount} coded · {suggestionCount} {suggestionCount === 1 ? "suggestion" : "suggestions"}</small></div>
      <div className="reader-legend">
        <span><i className="legend-accepted" /> Accepted</span>
        <span><i className="legend-suggested" /> Suggestion</span>
        <label><input type="checkbox" checked={showSuggestions} onChange={(event) => setShowSuggestions(event.target.checked)} /> Show suggestions</label>
        <Link className="btn-quiet toolbar-link" to={`/notes?about=document:${doc.id}`} title="Memos about this document">Notes</Link>
      </div>
    </div>
    <div className="document-page" ref={pageRef}><div className="document-heading"><span className="document-type">{fileTypeLabel(doc.filename)}</span><div><h1>{doc.filename}</h1><p>{doc.character_count.toLocaleString()} characters</p></div></div>
      <div className="document-summary">
        <button className="summary-toggle" aria-expanded={showSummary} onClick={() => setShowSummary((value) => !value)}>{showSummary ? "⌄" : "›"} Document summary</button>
        {showSummary && <>
          <div className="summary-stats">
            <div><strong>{summaryCodes.length}</strong><span>Codes</span></div>
            <div><strong>{codedCount}</strong><span>Passages</span></div>
            <div><strong>{Math.round(coverageOf(annotations, doc.character_count) * 100)}%</strong><span>Coverage</span></div>
            <div><strong>{suggestionCount}</strong><span>Suggestions</span></div>
          </div>
          {summaryCodes.length === 0 ? <p className="reader-hint">No coding in this document yet. Select text to code it.</p> : <div className="summary-codes">
            {(showAllCodes ? summaryCodes : summaryCodes.slice(0, 8)).map((row) => <button key={row.id} onClick={() => jumpToCode(row.id)} title="Jump to the first passage">
              <span className="code-swatch" style={{ "--code-color": row.color }} /><span className="summary-code-name">{row.name}</span><b>{row.count}</b>
              <span className="summary-code-bar"><i style={{ width: `${(row.count / summaryCodes[0].count) * 100}%`, background: row.color }} /></span>
            </button>)}
            {summaryCodes.length > 8 && <button className="summary-more" onClick={() => setShowAllCodes((value) => !value)}>{showAllCodes ? "Show fewer" : `+ ${summaryCodes.length - 8} more`}</button>}
          </div>}
          {summary && summary.length > 0 && <><small className="summary-label">Key sentences</small><ul>{summary.map((sentence) => <li key={sentence.index}>{sentence.text}</li>)}</ul></>}
        </>}
      </div>
      {error && <p className="search-error">{error}</p>}
      <div className="document-body">
      <div className="document-text" ref={textRef} onMouseUp={pickSelection}>
        {segments.map((segment) => {
          const text = doc.text.slice(segment.start, segment.end);
          const real = segment.annotations.filter((a) => a.id !== FOCUS_ID);
          const inFocus = real.length !== segment.annotations.length;
          const flash = inFocus && flashing ? " passage-flash" : "";
          if (real.length === 0) {
            if (!inFocus) return <span key={segment.start} data-start={segment.start}>{text}</span>;
            return <mark key={segment.start} className={`passage-focus${flash}`} data-start={segment.start}>{text}</mark>;
          }
          const accepted = real.find((a) => a.status === "accepted");
          const color = (accepted ?? real[0]).code_color;
          return <mark
            key={segment.start}
            data-start={segment.start}
            className={`${accepted ? "mark-accepted" : "mark-suggested"}${flash}`}
            style={{ "--mark-color": color, "--mark-fill": accepted ? `${color}40` : "transparent" }}
            title={real.map(describe).join(", ")}
            onClick={(event) => openPopover(event, segment)}
          >{text}</mark>;
        })}
        {popover && popoverItems.length > 0 && <div className="annotation-popover" ref={popoverRef} style={{ top: popover.top, left: popover.left }} role="dialog" aria-label="Codes on this passage">
          {popoverItems.map((annotation) => <div className="popover-row" key={annotation.id}>
            <span className="code-swatch" style={{ "--code-color": annotation.code_color }} />
            <span className="popover-copy"><strong>{annotation.code_name}</strong><small>{annotation.status === "accepted" ? "Accepted" : `Suggested · ${Math.round(annotation.confidence_score * 100)}% match`}</small></span>
            {annotation.status === "accepted"
              ? <button className="quiet-button" disabled={busyId === annotation.id} onClick={() => act(annotation, "remove")}>Remove</button>
              : <><button className="accept-button" disabled={busyId === annotation.id} onClick={() => act(annotation, "accept")}>Accept</button><button className="quiet-button" disabled={busyId === annotation.id} onClick={() => act(annotation, "reject")}>Reject</button></>}
          </div>)}
        </div>}
        {selection && <div className="annotation-popover selection-popover" ref={popoverRef} style={{ top: selection.top, left: selection.left }} role="dialog" aria-label="Code the selected text">
          <p className="selection-quote">“{doc.text.slice(selection.start, Math.min(selection.end, selection.start + 90))}{selection.end - selection.start > 90 ? "…" : ""}”</p>
          <div className="selection-row">
            <select value={chosenCode} onChange={chooseSelectionCode} aria-label="Code">
              {codeRows.length === 0 && <option value="" disabled>No codes yet</option>}
              {codeRows.map(({ code, depth }) => <option key={code.id} value={code.id}>{`${"  ".repeat(depth)}${code.name}`}</option>)}
              <option value={NEW_CODE}>+ New code…</option>
            </select>
            <button className="accept-button" disabled={!chosenCode || busyId === "selection"} onClick={() => codeSelection()}>{busyId === "selection" ? "Coding…" : "Code"}</button>
          </div>
        </div>}
      </div>
      {stripes.length > 0 && <div className="coding-stripes" style={{ width: `${laneCount * 18}px` }} aria-hidden="true">
        {stripes.map(({ annotation, top, height, lane }) => <div
          key={annotation.id}
          className={`coding-stripe ${annotation.status === "accepted" ? "" : "suggested"}`}
          style={{ top, height, left: lane * 18, "--code-color": annotation.code_color }}
          title={describe(annotation)}
        ><span>{annotation.code_name}</span></div>)}
      </div>}
      </div>
    </div>
  </section>
  {panel({ onApply: (codeId) => codeSelection(codeId), onNewCode: newCodeForSelection, onJump: jumpToCode })}</>;
}

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { deleteAnnotation, listAnnotations, rejectAnnotation, updateAnnotation } from "../api";
import { fileTypeLabel } from "./fileType";
import { buildSegments } from "./segments";

const FOCUS_ID = "__focus__";
const FLASH_MS = 2000;

function describe(annotation) {
  return annotation.status === "accepted"
    ? `${annotation.code_name} (accepted)`
    : `${annotation.code_name} (suggested ${Math.round(annotation.confidence_score * 100)}%)`;
}

// Middle pane of /documents: the document text with its codes highlighted.
// focusPassage ({ documentId, startChar, endChar }) scrolls to and flashes a passage.
export default function DocumentReader({ doc, focusPassage, reloadCodes }) {
  const [annotations, setAnnotations] = useState([]);
  const [showSuggestions, setShowSuggestions] = useState(true);
  const [popover, setPopover] = useState(null); // { start, top, left }
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState("");
  const [flashing, setFlashing] = useState(false);
  const textRef = useRef(null);
  const popoverRef = useRef(null);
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
    loadAnnotations();
  }, [loadAnnotations]);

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

  if (!doc) return <section className="reader"><div className="document-page"><p className="empty-note">Select or add a file to read it.</p></div></section>;

  const codedCount = annotations.filter((a) => a.status === "accepted").length;
  const suggestionCount = annotations.length - codedCount;

  const openPopover = (event, segment) => {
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

  const popoverSegment = popover && segments.find((segment) => segment.start === popover.start);
  const popoverItems = popoverSegment?.annotations.filter((a) => a.id !== FOCUS_ID) ?? [];

  return <section className="reader">
    <div className="reader-toolbar">
      <div><strong>{doc.filename}</strong><small>{codedCount} coded · {suggestionCount} {suggestionCount === 1 ? "suggestion" : "suggestions"}</small></div>
      <div className="reader-legend">
        <span><i className="legend-accepted" /> Accepted</span>
        <span><i className="legend-suggested" /> Suggestion</span>
        <label><input type="checkbox" checked={showSuggestions} onChange={(event) => setShowSuggestions(event.target.checked)} /> Show suggestions</label>
      </div>
    </div>
    <div className="document-page"><div className="document-heading"><span className="document-type">{fileTypeLabel(doc.filename)}</span><div><h1>{doc.filename}</h1><p>{doc.character_count.toLocaleString()} characters</p></div></div>
      {error && <p className="search-error">{error}</p>}
      <div className="document-text" ref={textRef}>
        {segments.map((segment) => {
          const text = doc.text.slice(segment.start, segment.end);
          const real = segment.annotations.filter((a) => a.id !== FOCUS_ID);
          const inFocus = real.length !== segment.annotations.length;
          const flash = inFocus && flashing ? " passage-flash" : "";
          if (real.length === 0) {
            if (!inFocus) return <span key={segment.start}>{text}</span>;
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
      </div>
    </div>
  </section>;
}

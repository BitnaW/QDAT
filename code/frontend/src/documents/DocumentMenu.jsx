import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";

// ⋮ menu on a document row: Open, Notes, Remove. Clicks stop here so the row
// is not selected by accident (only Open selects it).
export default function DocumentMenu({ doc, onOpen, onRemove }) {
  const [open, setOpen] = useState(false);
  const wrapRef = useRef(null);
  const buttonRef = useRef(null);
  const navigate = useNavigate();

  const close = (refocus = true) => {
    setOpen(false);
    if (refocus) buttonRef.current?.focus();
  };

  // Close on an outside click; a custom event keeps only one menu open at a time.
  useEffect(() => {
    if (!open) return undefined;
    const onDown = (event) => !wrapRef.current?.contains(event.target) && close(false);
    const onOther = (event) => event.detail !== doc.id && close(false);
    document.addEventListener("mousedown", onDown);
    window.addEventListener("document-menu-open", onOther);
    wrapRef.current?.querySelector("[role=menuitem]")?.focus();
    return () => {
      document.removeEventListener("mousedown", onDown);
      window.removeEventListener("document-menu-open", onOther);
    };
  }, [open]);

  const toggle = (event) => {
    event.stopPropagation();
    if (!open) window.dispatchEvent(new CustomEvent("document-menu-open", { detail: doc.id }));
    setOpen(!open);
  };

  const onKeyDown = (event) => {
    event.stopPropagation();
    if (event.key === "Escape") {
      event.preventDefault();
      close();
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const items = [...wrapRef.current.querySelectorAll("[role=menuitem]")];
      const at = items.indexOf(document.activeElement);
      const step = event.key === "ArrowDown" ? 1 : -1;
      items[(at + step + items.length) % items.length]?.focus();
    }
  };

  const pick = (action) => (event) => {
    event.stopPropagation();
    close();
    action();
  };

  return <span className="item-menu" ref={wrapRef} onKeyDown={onKeyDown} onClick={(event) => event.stopPropagation()}>
    <button ref={buttonRef} className="item-menu-button" aria-label={`More actions for ${doc.filename}`} aria-haspopup="menu" aria-expanded={open} onClick={toggle}>⋮</button>
    {open && <div className="item-menu-list" role="menu">
      <button role="menuitem" onClick={pick(onOpen)}>Open</button>
      <button role="menuitem" onClick={pick(() => navigate(`/notes?about=document:${doc.id}`))}>Notes</button>
      <hr />
      <button role="menuitem" className="danger-item" onClick={pick(onRemove)}>Remove document…</button>
    </div>}
  </span>;
}

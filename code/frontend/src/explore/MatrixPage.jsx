import { useEffect, useState } from "react";
import { getCodeMatrix, listAnnotations, reportCsvUrl } from "../api";
import { codesInTreeOrder } from "./codeOrder";

// /visualizations: how often each code was applied in each document. Click a
// count to read those passages.
export default function MatrixPage({ openPassage }) {
  const [matrix, setMatrix] = useState(null);
  const [error, setError] = useState("");
  const [cell, setCell] = useState(null);
  const [passages, setPassages] = useState([]);

  useEffect(() => {
    getCodeMatrix().then(setMatrix).catch((err) => setError(err.message));
  }, []);
  useEffect(() => {
    if (!cell) return setPassages([]);
    listAnnotations({ documentId: cell.document.id, codeId: cell.code.id, status: "accepted" }).then(setPassages).catch((err) => setError(err.message));
  }, [cell]);

  const header = <><p className="eyebrow">Explore</p><h1>Visualizations</h1><p className="subtitle">Code-by-document matrix: how many accepted passages each code has in each document.</p></>;
  if (error) return <div className="report-page">{header}<p className="search-error">{error}</p></div>;
  if (!matrix) return <div className="report-page">{header}</div>;

  const counts = new Map(matrix.cells.map((c) => [`${c.code_id}|${c.document_id}`, c.count]));
  const rows = codesInTreeOrder(matrix.codes);
  const columnTotals = matrix.documents.map((doc) => matrix.codes.reduce((sum, code) => sum + (counts.get(`${code.id}|${doc.id}`) ?? 0), 0));
  const empty = matrix.codes.length === 0 || matrix.documents.length === 0;

  return <div className="report-page">
    <div className="report-header"><div>{header}</div>{!empty && <a className="btn-quiet export-button" href={reportCsvUrl("matrix")} download>Export CSV</a>}</div>
    {empty ? <p className="autocode-empty">Add documents and codes, then code some passages to fill the matrix.</p> : <>
      <div className="matrix-scroll"><table className="code-matrix">
        <thead><tr><th className="matrix-corner">Code</th>{matrix.documents.map((doc) => <th key={doc.id} title={doc.filename}><span>{doc.filename}</span></th>)}<th className="matrix-total">Total</th></tr></thead>
        <tbody>{rows.map(({ code, depth }) => {
          const values = matrix.documents.map((doc) => counts.get(`${code.id}|${doc.id}`) ?? 0);
          return <tr key={code.id}>
            <th scope="row" style={{ paddingLeft: 12 + depth * 16 }}><i className="code-swatch" style={{ background: code.color }} />{code.name}</th>
            {matrix.documents.map((doc, index) => {
              const count = values[index];
              const active = cell?.code.id === code.id && cell?.document.id === doc.id;
              const strength = matrix.max_count ? count / matrix.max_count : 0;
              return <td key={doc.id}>{count > 0
                ? <button className={`matrix-cell ${strength < 0.45 ? "light" : ""} ${active ? "active" : ""}`} style={{ "--strength": strength.toFixed(2) }} aria-label={`${count} passages of ${code.name} in ${doc.filename}`} onClick={() => setCell(active ? null : { code, document: doc })}>{count}</button>
                : <span className="matrix-zero">·</span>}</td>;
            })}
            <td className="matrix-total">{values.reduce((a, b) => a + b, 0)}</td>
          </tr>;
        })}</tbody>
        <tfoot><tr><th scope="row">Total</th>{columnTotals.map((total, index) => <td key={matrix.documents[index].id}>{total}</td>)}<td className="matrix-total">{columnTotals.reduce((a, b) => a + b, 0)}</td></tr></tfoot>
      </table></div>
      {cell && <section className="matrix-passages">
        <div className="card-title"><h2><i className="code-swatch" style={{ background: cell.code.color }} />{cell.code.name} in {cell.document.filename}</h2><button className="btn-link" onClick={() => setCell(null)}>Close</button></div>
        {passages.map((p) => <button key={p.id} className="report-quote" onClick={() => openPassage(p.document_id, p.start_char, p.end_char)}>“{p.selected_text}”<small>Open in document →</small></button>)}
      </section>}
    </>}
  </div>;
}

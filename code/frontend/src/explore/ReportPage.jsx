import { useEffect, useState } from "react";
import { getProjectReport, reportCsvUrl } from "../api";
import { codesInTreeOrder } from "./codeOrder";

// /reports: a summary of the whole project: codes with counts and example
// quotes, documents, and project notes. Exports to CSV, or print to PDF.
export default function ReportPage({ projectName, openPassage }) {
  const [report, setReport] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    getProjectReport().then(setReport).catch((err) => setError(err.message));
  }, []);

  const header = <><p className="eyebrow">Explore</p><h1>Reports</h1><p className="subtitle">{projectName ? `${projectName}: ` : ""}what was coded across all documents. Only accepted passages are counted.</p></>;
  if (error) return <div className="report-page">{header}<p className="search-error">{error}</p></div>;
  if (!report) return <div className="report-page">{header}</div>;

  const byId = new Map(report.codes.map((code) => [code.id, code]));
  const rows = codesInTreeOrder(report.codes).map(({ code, depth }) => ({ code: byId.get(code.id), depth }));
  return <div className="report-page">
    <div className="report-header"><div>{header}</div>
      <div className="report-exports"><a className="btn-quiet export-button" href={reportCsvUrl("summary")} download>Summary CSV</a><a className="btn-quiet export-button" href={reportCsvUrl("passages")} download>Coded passages CSV</a><button className="btn-quiet export-button" onClick={() => window.print()}>Print</button></div></div>

    <div className="report-stats">
      <div><strong>{report.document_count}</strong><span>Documents</span></div>
      <div><strong>{report.code_count}</strong><span>Codes</span></div>
      <div><strong>{report.passage_count}</strong><span>Coded passages</span></div>
      <div><strong>{report.pending_suggestions}</strong><span>Suggestions to review</span></div>
    </div>

    <section className="report-section">
      <h2>Codes</h2>
      {rows.length === 0 && <p className="autocode-empty">No codes yet.</p>}
      {rows.map(({ code, depth }) => <article className="report-code" key={code.id} style={{ marginLeft: depth * 20 }}>
        <header><i className="code-swatch" style={{ background: code.color }} /><strong>{code.name}</strong><span>{code.passages} {code.passages === 1 ? "passage" : "passages"} in {code.documents} {code.documents === 1 ? "document" : "documents"}</span></header>
        {code.description && <p className="report-description">{code.description}</p>}
        {code.examples.map((example) => <button key={`${example.document_id}-${example.start_char}`} className="report-quote" onClick={() => openPassage(example.document_id, example.start_char, example.end_char)}>“{example.text}”<small>{example.filename}</small></button>)}
      </article>)}
    </section>

    <section className="report-section">
      <h2>Documents</h2>
      {report.documents.length === 0 ? <p className="autocode-empty">No documents yet.</p> : <table className="report-table">
        <thead><tr><th>Document</th><th>Coded passages</th><th>Codes used</th></tr></thead>
        <tbody>{report.documents.map((doc) => <tr key={doc.id}><td>{doc.filename}</td><td>{doc.passages}</td><td>{doc.codes}</td></tr>)}</tbody>
      </table>}
    </section>

    {report.notes.length > 0 && <section className="report-section">
      <h2>Project notes</h2>
      {report.notes.map((note) => <article className="report-note" key={note.id}><strong>{note.title || "Untitled note"}</strong><p>{note.body}</p></article>)}
    </section>}
  </div>;
}

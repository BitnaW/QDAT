"""Read-only views across the whole project: the code-by-document matrix,
the project report, and CSV exports of both.

Only accepted passages are counted. Pending autocode suggestions are left out
until someone accepts them.
"""

import csv
import io
from collections import Counter, defaultdict

from fastapi import APIRouter, Request
from fastapi.responses import Response
from pydantic import BaseModel

from app.notes import NoteOut, list_notes_for

router = APIRouter(prefix="/api/reports")

EXAMPLES_PER_CODE = 3


class MatrixDocument(BaseModel):
    id: str
    filename: str


class MatrixCode(BaseModel):
    id: str
    name: str
    color: str
    parent_id: str | None


class MatrixCell(BaseModel):
    code_id: str
    document_id: str
    count: int


class Matrix(BaseModel):
    documents: list[MatrixDocument]
    codes: list[MatrixCode]
    cells: list[MatrixCell]
    max_count: int


class Example(BaseModel):
    document_id: str
    filename: str
    text: str
    start_char: int
    end_char: int


class CodeSummary(BaseModel):
    id: str
    name: str
    color: str
    parent_id: str | None
    description: str | None
    passages: int
    documents: int
    examples: list[Example]


class DocumentSummary(BaseModel):
    id: str
    filename: str
    passages: int
    codes: int


class ProjectReport(BaseModel):
    document_count: int
    code_count: int
    passage_count: int
    pending_suggestions: int
    codes: list[CodeSummary]
    documents: list[DocumentSummary]
    notes: list[NoteOut]


def _accepted(request: Request):
    return request.app.state.coding_store.list_annotations(verified=True)


def build_matrix(request: Request) -> Matrix:
    documents = request.app.state.store.list_documents()
    codes = request.app.state.coding_store.list_codes()
    counts = Counter((a.code_id, a.document_id) for a in _accepted(request))
    return Matrix(
        documents=[MatrixDocument(id=d.id, filename=d.filename) for d in documents],
        codes=[MatrixCode(id=c.id, name=c.name, color=c.color, parent_id=c.parent_id) for c in codes],
        cells=[MatrixCell(code_id=c, document_id=d, count=n) for (c, d), n in counts.items()],
        max_count=max(counts.values(), default=0),
    )


def build_report(request: Request) -> ProjectReport:
    store = request.app.state.store
    coding = request.app.state.coding_store
    documents = store.list_documents()
    names = {d.id: d.filename for d in documents}
    codes = coding.list_codes()
    accepted = _accepted(request)
    by_code = defaultdict(list)
    by_document = defaultdict(list)
    for a in accepted:
        by_code[a.code_id].append(a)
        by_document[a.document_id].append(a)

    def examples(passages):
        # One example from each document first, so quotes show the spread.
        picked, seen = [], set()
        for a in passages:
            if a.document_id not in seen:
                picked.append(a)
                seen.add(a.document_id)
        picked += [a for a in passages if a not in picked]
        return [
            Example(document_id=a.document_id, filename=names.get(a.document_id, ""), text=a.selected_text,
                    start_char=a.start_char, end_char=a.end_char)
            for a in picked[:EXAMPLES_PER_CODE]
        ]

    return ProjectReport(
        document_count=len(documents),
        code_count=len(codes),
        passage_count=len(accepted),
        pending_suggestions=len(coding.list_annotations(verified=False)),
        codes=[
            CodeSummary(
                id=c.id, name=c.name, color=c.color, parent_id=c.parent_id, description=c.description,
                passages=len(by_code[c.id]), documents=len({a.document_id for a in by_code[c.id]}),
                examples=examples(by_code[c.id]),
            )
            for c in codes
        ],
        documents=[
            DocumentSummary(id=d.id, filename=d.filename, passages=len(by_document[d.id]),
                            codes=len({a.code_id for a in by_document[d.id]}))
            for d in documents
        ],
        notes=list_notes_for(request, "project"),
    )


def _csv(rows: list[list], filename: str) -> Response:
    out = io.StringIO()
    csv.writer(out).writerows(rows)
    # A byte order mark lets Excel open the file as UTF-8.
    return Response(
        "﻿" + out.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/matrix")
def matrix(request: Request) -> Matrix:
    """Count accepted passages for every code in every document."""
    return build_matrix(request)


@router.get("/matrix.csv")
def matrix_csv(request: Request) -> Response:
    data = build_matrix(request)
    counts = {(c.code_id, c.document_id): c.count for c in data.cells}
    rows = [["Code"] + [d.filename for d in data.documents] + ["Total"]]
    for code in data.codes:
        row = [counts.get((code.id, d.id), 0) for d in data.documents]
        rows.append([code.name] + row + [sum(row)])
    return _csv(rows, "qdat-code-document-matrix.csv")


@router.get("/summary")
def summary(request: Request) -> ProjectReport:
    """Codes with their counts and example quotes, documents, and project notes."""
    return build_report(request)


@router.get("/summary.csv")
def summary_csv(request: Request) -> Response:
    report = build_report(request)
    parents = {c.id: c.name for c in report.codes}
    rows = [["Code", "Parent code", "Description", "Passages", "Documents", "Example 1", "Example 2", "Example 3"]]
    for c in report.codes:
        quotes = [f"{e.text} ({e.filename})" for e in c.examples]
        rows.append([c.name, parents.get(c.parent_id, ""), c.description or "", c.passages, c.documents]
                    + quotes + [""] * (EXAMPLES_PER_CODE - len(quotes)))
    return _csv(rows, "qdat-report-summary.csv")


@router.get("/passages.csv")
def passages_csv(request: Request) -> Response:
    """Every accepted passage, one row each, for analysis in a spreadsheet."""
    names = {d.id: d.filename for d in request.app.state.store.list_documents()}
    codes = {c.id: c.name for c in request.app.state.coding_store.list_codes()}
    rows = [["Code", "Document", "Passage", "Start", "End"]]
    for a in _accepted(request):
        rows.append([codes.get(a.code_id, ""), names.get(a.document_id, ""), a.selected_text, a.start_char, a.end_char])
    return _csv(rows, "qdat-coded-passages.csv")

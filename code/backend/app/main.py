"""HTTP API entry point for the QDAT backend."""

import os
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.coding.store import DocumentStats, covered_characters
from app.notes import note_counts_by_document, router as notes_router
from app.reports import router as reports_router
from app.autocoding.api import router as autocoding_router
from app.coding import CodingStore
from app.coding.api import router as coding_router
from app.projects import DuplicateProjectError, ProjectManager, UnknownProjectError
from app.embedding import get_embedding_service
from app.parser import (
    EmptyDocumentError,
    UnsupportedFileTypeError,
    parse_document,
)
from app.schemas import (
    DocumentDetail,
    DocumentSummary,
    DocumentSummaryText,
    HistoryResult,
    HistoryStatus,
    ProjectCreate,
    ProjectList,
    ProjectOut,
    ProjectUpdate,
    SearchHit,
    SearchRequest,
    SearchResponse,
    SummarySentence,
)
from app.search import SentenceStore


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the embedding model and open the saved data once at startup."""
    os.environ.setdefault("QDAT_EMBEDDING_MODEL", "minilm")
    app.state.embedding_service = get_embedding_service()
    manager = ProjectManager.from_env()
    app.state.projects = manager
    use_project(app, manager.active.id)
    yield
    manager.close()


def use_project(app: FastAPI, project_id: str) -> None:
    """Open a project and point every endpoint at its stores.

    Stores are kept per project, so switching back is instant and keeps that
    project's undo history.
    """
    manager: ProjectManager = app.state.projects
    db = manager.open(project_id)
    workspaces = manager.workspaces
    if project_id not in workspaces:
        workspaces[project_id] = (SentenceStore(db), CodingStore(db))
    app.state.store, app.state.coding_store = workspaces[project_id]


app = FastAPI(title="QDAT Backend", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(coding_router)
app.include_router(autocoding_router)
app.include_router(notes_router)
app.include_router(reports_router)


# Undo / redo

# Requests that change data, with the label shown on the Undo button.
# The first pattern that matches the method and path wins.
_ACTION_LABELS = [
    ("POST", r"/api/documents", "upload document"),
    ("DELETE", r"/api/documents/[^/]+", "delete document"),
    ("POST", r"/api/codes", "create code"),
    ("PATCH", r"/api/codes/[^/]+", "edit code"),
    ("DELETE", r"/api/codes/[^/]+", "delete code"),
    ("POST", r"/api/codes/[^/]+/merge", "merge codes"),
    ("POST", r"/api/codes/[^/]+/split", "split code"),
    ("POST", r"/api/annotations/reassign", "move passages"),
    ("POST", r"/api/annotations", "code passage"),
    ("POST", r"/api/annotations/bulk", "review suggestions"),
    ("PATCH", r"/api/annotations/[^/]+", "accept passage"),
    ("DELETE", r"/api/annotations/[^/]+", "remove passage"),
    ("POST", r"/api/annotations/[^/]+/reject", "reject suggestion"),
    ("POST", r"/api/autocode/deductive", "suggest from codebook"),
    ("POST", r"/api/autocode/themes/accept", "accept theme"),
    ("POST", r"/api/notes", "add note"),
    ("PATCH", r"/api/notes/[^/]+", "edit note"),
    ("DELETE", r"/api/notes/[^/]+", "delete note"),
]
_NOT_RECORDED = {"/api/undo", "/api/redo"}
_NOT_RECORDED_PREFIXES = ("/api/projects",)


def _action_label(method: str, path: str) -> str:
    for action_method, pattern, label in _ACTION_LABELS:
        if method == action_method and re.fullmatch(pattern, path):
            return label
    return "change"


def _history(app: FastAPI):
    store = getattr(app.state, "store", None)
    return store.db.history if store is not None else None


@app.middleware("http")
async def record_history(request: Request, call_next):
    """Make every request that changes saved data one undoable step.

    Requests that only read (searching, discovering themes) write nothing,
    so no step is recorded for them.
    """
    path = request.url.path
    if (
        request.method not in {"POST", "PATCH", "PUT", "DELETE"}
        or not path.startswith("/api/")
        or path in _NOT_RECORDED
        or path.startswith(_NOT_RECORDED_PREFIXES)
    ):
        return await call_next(request)
    history = _history(request.app)
    if history is None:
        return await call_next(request)
    since = history.mark()
    response = await call_next(request)
    if response.status_code < 400:
        if history.commit(since, _action_label(request.method, path)):
            response.headers["X-QDAT-Changed"] = "1"
    return response


def _reload_stores(app: FastAPI) -> None:
    app.state.store.reload()
    app.state.coding_store.reload()


# Projects


def _manager(request: Request) -> ProjectManager:
    manager = getattr(request.app.state, "projects", None)
    if manager is None:
        raise HTTPException(status_code=503, detail="Projects are not available")
    return manager


def _project_list(manager: ProjectManager) -> ProjectList:
    return ProjectList(
        active_id=manager.active.id,
        projects=[ProjectOut(id=p.id, name=p.name, created_at=p.created_at) for p in manager.list()],
    )


@app.get("/api/projects")
def list_projects(request: Request) -> ProjectList:
    """Every project, and which one is open."""
    return _project_list(_manager(request))


@app.post("/api/projects", status_code=201)
def create_project(request: Request, body: ProjectCreate) -> ProjectList:
    """Create an empty project and open it."""
    manager = _manager(request)
    try:
        project = manager.create(body.name)
    except DuplicateProjectError as err:
        raise HTTPException(status_code=409, detail=str(err)) from err
    except ValueError as err:
        raise HTTPException(status_code=422, detail=str(err)) from err
    use_project(request.app, project.id)
    return _project_list(manager)


@app.post("/api/projects/{project_id}/open")
def open_project(request: Request, project_id: str) -> ProjectList:
    """Switch to another project."""
    manager = _manager(request)
    try:
        use_project(request.app, project_id)
    except UnknownProjectError as err:
        raise HTTPException(status_code=404, detail="Project not found") from err
    return _project_list(manager)


@app.patch("/api/projects/{project_id}")
def rename_project(request: Request, project_id: str, body: ProjectUpdate) -> ProjectList:
    """Rename a project."""
    manager = _manager(request)
    try:
        manager.rename(project_id, body.name)
    except UnknownProjectError as err:
        raise HTTPException(status_code=404, detail="Project not found") from err
    except DuplicateProjectError as err:
        raise HTTPException(status_code=409, detail=str(err)) from err
    except ValueError as err:
        raise HTTPException(status_code=422, detail=str(err)) from err
    return _project_list(manager)


@app.get("/api/history")
def history_status(request: Request) -> HistoryStatus:
    """Say whether Undo and Redo are available and what they would do."""
    return HistoryStatus(**_history(request.app).status())


@app.post("/api/undo")
def undo(request: Request) -> HistoryResult:
    """Reverse the most recent change. 409 if there is nothing to undo."""
    history = _history(request.app)
    label = history.undo()
    if label is None:
        raise HTTPException(status_code=409, detail="Nothing to undo")
    _reload_stores(request.app)
    return HistoryResult(done=label, **history.status())


@app.post("/api/redo")
def redo(request: Request) -> HistoryResult:
    """Repeat the change undone last. 409 if there is nothing to redo."""
    history = _history(request.app)
    label = history.redo()
    if label is None:
        raise HTTPException(status_code=409, detail="Nothing to redo")
    _reload_stores(request.app)
    return HistoryResult(done=label, **history.status())


@app.get("/api/health")
def health_check() -> dict[str, str]:
    """Return a simple response used to verify the backend is running."""
    return {"status": "ok", "message": "QDAT backend is running"}


@app.post("/api/documents/parse")
async def parse_uploaded_document(file: UploadFile = File(...)) -> dict:
    """Load an uploaded document and return every sentence with its offsets.

    Supports .txt, .md, .pdf and .docx. Offsets point into the extracted
    text so results can later be linked back to their source location.
    """
    data = await file.read()
    filename = file.filename or "upload"
    try:
        text, sentences = parse_document(filename, data)
    except UnsupportedFileTypeError as err:
        raise HTTPException(status_code=415, detail=str(err)) from err
    except EmptyDocumentError as err:
        raise HTTPException(status_code=422, detail=str(err)) from err

    return {
        "filename": filename,
        "character_count": len(text),
        "sentence_count": len(sentences),
        "sentences": [
            {
                "index": s.index,
                "text": s.text,
                "start_char": s.start_char,
                "end_char": s.end_char,
            }
            for s in sentences
        ],
    }


def _document_out(document, stats: DocumentStats, notes: int, detail: bool = False):
    """Build the API model for a document, with its coding totals."""
    fields = dict(
        id=document.id,
        filename=document.filename,
        character_count=len(document.text),
        sentence_count=len(document.sentences),
        code_count=stats.code_count,
        passage_count=stats.passage_count,
        suggestion_count=stats.suggestion_count,
        coverage=(
            round(covered_characters(stats.spans) / len(document.text), 4)
            if document.text
            else 0.0
        ),
        note_count=notes,
    )
    if detail:
        return DocumentDetail(**fields, text=document.text)
    return DocumentSummary(**fields)


@app.post("/api/documents")
async def upload_document(
    request: Request, file: UploadFile = File(...)
) -> DocumentSummary:
    """Parse an uploaded document, embed its sentences, and store them."""
    data = await file.read()
    filename = file.filename or "upload"
    try:
        text, sentences = parse_document(filename, data)
    except UnsupportedFileTypeError as err:
        raise HTTPException(status_code=415, detail=str(err)) from err
    except EmptyDocumentError as err:
        raise HTTPException(status_code=422, detail=str(err)) from err

    vectors = request.app.state.embedding_service.embed_text_units(
        [s.text for s in sentences]
    )
    document = request.app.state.store.add_document(filename, text, sentences, vectors)
    return _document_out(document, DocumentStats(), 0)


@app.get("/api/documents")
def list_documents(request: Request) -> list[DocumentSummary]:
    """Return every uploaded document with its sentence count."""
    stats = request.app.state.coding_store.document_stats()
    notes = note_counts_by_document(request)
    return [
        _document_out(d, stats.get(d.id, DocumentStats()), notes.get(d.id, 0))
        for d in request.app.state.store.list_documents()
    ]


@app.get("/api/documents/{document_id}")
def get_document(request: Request, document_id: str) -> DocumentDetail:
    """Return the full text of one uploaded document."""
    document = request.app.state.store.get_document(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    stats = request.app.state.coding_store.document_stats()
    notes = note_counts_by_document(request)
    return _document_out(
        document, stats.get(document.id, DocumentStats()), notes.get(document.id, 0), True
    )


@app.delete("/api/documents/{document_id}", status_code=204)
def delete_document(request: Request, document_id: str) -> Response:
    """Delete a document with its sentences and every passage coded in it."""
    if request.app.state.store.get_document(document_id) is None:
        raise HTTPException(status_code=404, detail="Document not found")
    request.app.state.coding_store.remove_document(document_id)
    request.app.state.store.delete_document(document_id)
    return Response(status_code=204)


@app.get("/api/documents/{document_id}/summary")
def summarize_document(
    request: Request, document_id: str, sentences: int = Query(3, ge=1, le=20)
) -> DocumentSummaryText:
    """Return the sentences that best sum up a document, in reading order."""
    try:
        chosen = request.app.state.store.summarize(document_id, sentences)
    except KeyError as err:
        raise HTTPException(status_code=404, detail="Document not found") from err
    return DocumentSummaryText(
        document_id=document_id,
        sentences=[
            SummarySentence(
                index=s.index, text=s.text, start_char=s.start_char, end_char=s.end_char
            )
            for s in chosen
        ],
    )


@app.post("/api/search")
def search(request: Request, body: SearchRequest) -> SearchResponse:
    """Return the stored sentences most similar in meaning to the query."""
    if not body.query.strip():
        raise HTTPException(status_code=400, detail="Query is empty")

    query_vector = request.app.state.embedding_service.embed_query(body.query)
    if body.max_threshold < body.threshold:
        raise HTTPException(
            status_code=400, detail="max_threshold must not be below threshold"
        )
    results = request.app.state.store.search(
        query_vector, body.top_k, body.threshold, body.max_threshold
    )
    return SearchResponse(
        query=body.query,
        results=[
            SearchHit(
                document_id=r.document_id,
                filename=r.filename,
                text=r.text,
                start_char=r.start_char,
                end_char=r.end_char,
                similarity=round(r.similarity, 3),
            )
            for r in results
        ],
    )

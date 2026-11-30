"""HTTP endpoints for autocoding."""

from dataclasses import asdict

from fastapi import APIRouter, HTTPException, Request

from app.autocoding.inductive import (
    InvalidClusterCountError,
    TooManySentencesError,
    find_themes,
)
from app.autocoding.schemas import (
    ThemeAccept,
    ThemeAcceptResponse,
    ThemeOut,
    ThemeRequest,
    ThemeResponse,
)
from app.coding.api import code_out
from app.coding.store import DuplicateCodeError

router = APIRouter(prefix="/api/autocode")


@router.post("/themes")
def themes(request: Request, body: ThemeRequest) -> ThemeResponse:
    """Group stored sentences into candidate themes. Nothing is saved."""
    sentence_store = request.app.state.store
    if not any(d.sentences for d in sentence_store.list_documents()):
        raise HTTPException(status_code=400, detail="Upload documents first")
    for document_id in body.document_ids or []:
        if sentence_store.get_document(document_id) is None:
            raise HTTPException(
                status_code=404, detail=f"Unknown document: {document_id}"
            )
    try:
        result = find_themes(
            sentence_store,
            request.app.state.coding_store,
            document_ids=body.document_ids,
            similarity_threshold=body.similarity_threshold,
            n_clusters=body.n_clusters,
            min_cluster_size=body.min_cluster_size,
            min_words=body.min_words,
            exclude_coded=body.exclude_coded,
            max_themes=body.max_themes,
        )
    except (TooManySentencesError, InvalidClusterCountError) as err:
        raise HTTPException(status_code=422, detail=str(err)) from err
    return ThemeResponse(
        sentence_count=result.sentence_count,
        unclustered_count=result.unclustered_count,
        themes=[ThemeOut(**asdict(theme)) for theme in result.themes],
    )


@router.post("/themes/accept", status_code=201)
def accept_theme(request: Request, body: ThemeAccept) -> ThemeAcceptResponse:
    """Turn a theme into a new AI-generated code whose sentences become suggestions.

    Every member is checked before the code is created, so a bad request
    creates nothing.
    """
    sentence_store = request.app.state.store
    coding_store = request.app.state.coding_store

    spans = []
    for member in body.members:
        document = sentence_store.get_document(member.document_id)
        if document is None:
            raise HTTPException(
                status_code=404, detail=f"Unknown document: {member.document_id}"
            )
        if not 0 <= member.start_char < member.end_char <= len(document.text):
            raise HTTPException(
                status_code=422,
                detail="Offsets must satisfy 0 <= start_char < end_char <= document length",
            )
        spans.append((document, member))

    try:
        code = coding_store.create_code(
            body.name,
            description=body.description,
            color=body.color,
            is_ai_generated=True,
        )
    except DuplicateCodeError as err:
        raise HTTPException(status_code=409, detail=str(err)) from err

    created = 0
    seen: set[tuple[str, int, int]] = set()
    for document, member in spans:
        key = (document.id, member.start_char, member.end_char)
        if key in seen or coding_store.is_rejected(code.id, *key):
            continue
        seen.add(key)
        coding_store.add_annotation(
            document.id,
            code.id,
            member.start_char,
            member.end_char,
            document.text[member.start_char : member.end_char],
            confidence_score=member.similarity,
            is_ai_suggested=True,
            is_verified=False,
        )
        created += 1
    return ThemeAcceptResponse(code=code_out(coding_store, code), suggestions_created=created)

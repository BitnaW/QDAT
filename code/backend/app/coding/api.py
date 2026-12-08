"""HTTP endpoints for the codebook and annotations."""

from dataclasses import asdict
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response

from app.coding.schemas import (
    AnnotationCreate,
    AnnotationOut,
    AnnotationReassign,
    AnnotationUpdate,
    BulkAnnotationAction,
    BulkResult,
    CodeCreate,
    CodeMerge,
    CodeOut,
    CodeSplit,
    CodeUpdate,
)
from app.coding.store import (
    Annotation,
    Code,
    CodingStore,
    DuplicateCodeError,
    InvalidParentError,
    UnknownAnnotationError,
    UnknownCodeError,
)
from app.search import SentenceStore

router = APIRouter(prefix="/api")


def _coding_store(request: Request) -> CodingStore:
    return request.app.state.coding_store


def _sentence_store(request: Request) -> SentenceStore:
    return request.app.state.store


def code_out(store: CodingStore, code: Code) -> CodeOut:
    verified, suggested = store.counts(code.id)
    return CodeOut(**asdict(code), reference_count=verified, suggestion_count=suggested)


def annotation_out(request: Request, annotation: Annotation) -> AnnotationOut:
    """Convert a stored annotation to its API shape. Shared with other routers."""
    code = _coding_store(request).get_code(annotation.code_id)
    document = _sentence_store(request).get_document(annotation.document_id)
    return AnnotationOut(
        **asdict(annotation),
        status="accepted" if annotation.is_verified else "suggested",
        code_name=code.name if code else "",
        code_color=code.color if code else "",
        filename=document.filename if document else "",
    )


def _require_annotation(store: CodingStore, annotation_id: str) -> Annotation:
    annotation = store.get_annotation(annotation_id)
    if annotation is None:
        raise HTTPException(status_code=404, detail="Annotation not found")
    return annotation


# Codes


@router.get("/codes")
def list_codes(request: Request) -> list[CodeOut]:
    """Return every code in creation order with its annotation counts."""
    store = _coding_store(request)
    return [code_out(store, code) for code in store.list_codes()]


@router.post("/codes", status_code=201)
def create_code(request: Request, body: CodeCreate) -> CodeOut:
    """Add a code to the codebook."""
    store = _coding_store(request)
    try:
        code = store.create_code(
            body.name,
            description=body.description,
            color=body.color,
            parent_id=body.parent_id,
        )
    except DuplicateCodeError as err:
        raise HTTPException(status_code=409, detail=str(err)) from err
    except UnknownCodeError as err:
        raise HTTPException(status_code=404, detail="Parent code not found") from err
    return code_out(store, code)


@router.patch("/codes/{code_id}")
def update_code(request: Request, code_id: str, body: CodeUpdate) -> CodeOut:
    """Change a code's name, description, color or parent."""
    store = _coding_store(request)
    if store.get_code(code_id) is None:
        raise HTTPException(status_code=404, detail="Code not found")
    changes = {name: getattr(body, name) for name in body.model_fields_set}
    # A null name or color means "leave unchanged"; they cannot be cleared.
    for name in ("name", "color"):
        if changes.get(name, "") is None:
            del changes[name]
    try:
        code = store.update_code(code_id, **changes)
    except DuplicateCodeError as err:
        raise HTTPException(status_code=409, detail=str(err)) from err
    except InvalidParentError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err
    except UnknownCodeError as err:
        raise HTTPException(status_code=404, detail="Parent code not found") from err
    return code_out(store, code)


@router.delete("/codes/{code_id}", status_code=204)
def delete_code(request: Request, code_id: str, move_to: str | None = None) -> Response:
    """Delete a code and its child codes.

    Their annotations are deleted too, or moved to the code `move_to` names.
    """
    store = _coding_store(request)
    if store.get_code(code_id) is None:
        raise HTTPException(status_code=404, detail="Code not found")
    if move_to is not None and store.get_code(move_to) is None:
        raise HTTPException(status_code=404, detail="Code to move passages to not found")
    try:
        store.delete_code(code_id, move_to=move_to)
    except InvalidParentError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err
    return Response(status_code=204)


@router.post("/codes/{code_id}/merge")
def merge_codes(request: Request, code_id: str, body: CodeMerge) -> CodeOut:
    """Merge other codes into this one: their passages and child codes move here."""
    store = _coding_store(request)
    for cid in (code_id, *body.source_ids):
        if store.get_code(cid) is None:
            raise HTTPException(status_code=404, detail="Code not found")
    try:
        code = store.merge_codes(code_id, body.source_ids)
    except InvalidParentError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err
    except DuplicateCodeError as err:
        raise HTTPException(status_code=409, detail=str(err)) from err
    return code_out(store, code)


@router.post("/codes/{code_id}/split", status_code=201)
def split_code(request: Request, code_id: str, body: CodeSplit) -> CodeOut:
    """Move some of this code's passages to a new code next to it."""
    store = _coding_store(request)
    if store.get_code(code_id) is None:
        raise HTTPException(status_code=404, detail="Code not found")
    try:
        code = store.split_code(
            code_id, body.annotation_ids, body.name, body.description, body.color
        )
    except UnknownAnnotationError as err:
        raise HTTPException(status_code=404, detail="Annotation not found") from err
    except DuplicateCodeError as err:
        raise HTTPException(status_code=409, detail=str(err)) from err
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err
    return code_out(store, code)


# Annotations


@router.get("/annotations")
def list_annotations(
    request: Request,
    document_id: str | None = None,
    code_id: str | None = None,
    status: Literal["suggested", "accepted"] | None = None,
) -> list[AnnotationOut]:
    """Return annotations, optionally filtered by document, code and status."""
    verified = None if status is None else status == "accepted"
    annotations = _coding_store(request).list_annotations(
        document_id=document_id, code_id=code_id, verified=verified
    )
    return [annotation_out(request, a) for a in annotations]


@router.post("/annotations", status_code=201)
def create_annotation(request: Request, body: AnnotationCreate) -> AnnotationOut:
    """Code a span of a document by hand. The span is accepted immediately."""
    document = _sentence_store(request).get_document(body.document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    store = _coding_store(request)
    if store.get_code(body.code_id) is None:
        raise HTTPException(status_code=404, detail="Code not found")
    if not 0 <= body.start_char < body.end_char <= len(document.text):
        raise HTTPException(
            status_code=422,
            detail="Offsets must satisfy 0 <= start_char < end_char <= document length",
        )
    annotation = store.add_annotation(
        document.id,
        body.code_id,
        body.start_char,
        body.end_char,
        document.text[body.start_char : body.end_char],
        notes=body.notes,
    )
    return annotation_out(request, annotation)


@router.post("/annotations/bulk")
def bulk_annotations(request: Request, body: BulkAnnotationAction) -> BulkResult:
    """Accept or reject many annotations at once. Unknown ids are reported back."""
    store = _coding_store(request)
    updated = 0
    missing: list[str] = []
    for annotation_id in body.ids:
        try:
            if body.action == "accept":
                store.update_annotation(annotation_id, is_verified=True)
            else:
                store.reject_annotation(annotation_id)
        except UnknownAnnotationError:
            missing.append(annotation_id)
        else:
            updated += 1
    return BulkResult(updated=updated, missing=missing)


@router.post("/annotations/reassign")
def reassign_annotations(request: Request, body: AnnotationReassign) -> BulkResult:
    """Move passages to another code. Unknown ids are reported back."""
    store = _coding_store(request)
    if store.get_code(body.code_id) is None:
        raise HTTPException(status_code=404, detail="Code not found")
    missing = store.reassign_annotations(body.ids, body.code_id)
    return BulkResult(updated=len(body.ids) - len(missing), missing=missing)


@router.patch("/annotations/{annotation_id}")
def update_annotation(
    request: Request, annotation_id: str, body: AnnotationUpdate
) -> AnnotationOut:
    """Accept an annotation or change its notes."""
    store = _coding_store(request)
    _require_annotation(store, annotation_id)
    changes = {}
    if body.is_verified is not None:
        changes["is_verified"] = body.is_verified
    if "notes" in body.model_fields_set:
        changes["notes"] = body.notes
    annotation = store.update_annotation(annotation_id, **changes)
    return annotation_out(request, annotation)


@router.delete("/annotations/{annotation_id}", status_code=204)
def delete_annotation(request: Request, annotation_id: str) -> Response:
    """Remove an annotation. The span may be suggested again later."""
    store = _coding_store(request)
    _require_annotation(store, annotation_id)
    store.delete_annotation(annotation_id)
    return Response(status_code=204)


@router.post("/annotations/{annotation_id}/reject", status_code=204)
def reject_annotation(request: Request, annotation_id: str) -> Response:
    """Reject an AI suggestion so the same span is not suggested again."""
    store = _coding_store(request)
    annotation = _require_annotation(store, annotation_id)
    if not annotation.is_ai_suggested:
        raise HTTPException(
            status_code=400,
            detail="Only AI suggestions can be rejected; use DELETE",
        )
    store.reject_annotation(annotation_id)
    return Response(status_code=204)

"""HTTP endpoints for autocoding."""

from fastapi import APIRouter, HTTPException, Request

from app.autocoding.deductive import (
    AutocodingError,
    UnknownDocumentError,
    suggest_from_codebook,
)
from app.autocoding.schemas import (
    CodeSuggestions,
    DeductiveRequest,
    DeductiveResponse,
)
from app.coding.api import annotation_out
from app.coding.store import UnknownCodeError

router = APIRouter(prefix="/api/autocode")


@router.post("/deductive")
def deductive(request: Request, body: DeductiveRequest) -> DeductiveResponse:
    """Suggest stored sentences for existing codes, saved as unverified suggestions."""
    coding_store = request.app.state.coding_store
    try:
        results = suggest_from_codebook(
            coding_store,
            request.app.state.store,
            request.app.state.embedding_service,
            code_ids=body.code_ids,
            document_ids=body.document_ids,
            threshold=body.threshold,
            top_k_per_code=body.top_k_per_code,
        )
    except AutocodingError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err
    except (UnknownCodeError, UnknownDocumentError) as err:
        raise HTTPException(status_code=404, detail=str(err)) from err

    response = []
    for code_id, suggestions in results.items():
        # Each kept suggestion is the only unverified AI annotation on its span.
        saved = {
            (a.document_id, a.start_char, a.end_char): a
            for a in coding_store.list_annotations(code_id=code_id, verified=False)
            if a.is_ai_suggested
        }
        response.append(
            CodeSuggestions(
                code_id=code_id,
                code_name=coding_store.get_code(code_id).name,
                suggestion_count=len(suggestions),
                suggestions=[
                    annotation_out(
                        request, saved[(s.document_id, s.start_char, s.end_char)]
                    )
                    for s in suggestions
                ],
            )
        )
    return DeductiveResponse(threshold=body.threshold, results=response)

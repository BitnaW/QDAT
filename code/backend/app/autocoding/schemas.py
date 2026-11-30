"""Request and response models for the autocoding API."""

from pydantic import BaseModel, Field

from app.coding.schemas import AnnotationOut


class DeductiveRequest(BaseModel):
    code_ids: list[str] | None = None  # None means every code
    document_ids: list[str] | None = None  # None means every document
    threshold: float = Field(0.40, ge=-1.0, le=1.0)
    top_k_per_code: int | None = Field(25, ge=1, le=500)


class CodeSuggestions(BaseModel):
    code_id: str
    code_name: str
    suggestion_count: int
    suggestions: list[AnnotationOut]  # best score first


class DeductiveResponse(BaseModel):
    threshold: float
    results: list[CodeSuggestions]

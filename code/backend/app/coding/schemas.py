"""Request and response models for the codebook and annotation API."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

COLOR_PATTERN = r"^#[0-9a-fA-F]{6}$"


def _not_blank(name: str | None) -> str | None:
    """Reject names that are only whitespace."""
    if name is not None and not name.strip():
        raise ValueError("Name must not be blank")
    return name


class CodeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None
    color: str | None = Field(default=None, pattern=COLOR_PATTERN)
    parent_id: str | None = None

    _check_name = field_validator("name")(_not_blank)


class CodeUpdate(BaseModel):
    """Omitted fields are unchanged. An explicit null clears description and
    moves the code to the top level for parent_id."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None
    color: str | None = Field(default=None, pattern=COLOR_PATTERN)
    parent_id: str | None = None

    _check_name = field_validator("name")(_not_blank)


class CodeOut(BaseModel):
    id: str
    name: str
    description: str | None
    color: str
    parent_id: str | None
    is_ai_generated: bool
    created_at: datetime
    reference_count: int  # verified annotations
    suggestion_count: int  # unverified annotations


class AnnotationCreate(BaseModel):
    document_id: str
    code_id: str
    start_char: int = Field(ge=0)
    end_char: int
    notes: str | None = None


class AnnotationUpdate(BaseModel):
    """Omitted fields are unchanged. An explicit null clears notes."""

    is_verified: bool | None = None
    notes: str | None = None


class AnnotationOut(BaseModel):
    id: str
    document_id: str
    code_id: str
    start_char: int
    end_char: int
    selected_text: str
    confidence_score: float
    is_ai_suggested: bool
    is_verified: bool
    notes: str | None
    created_at: datetime
    status: Literal["suggested", "accepted"]
    code_name: str
    code_color: str
    filename: str


class BulkAnnotationAction(BaseModel):
    ids: list[str] = Field(min_length=1)
    action: Literal["accept", "reject"]


class BulkResult(BaseModel):
    updated: int
    missing: list[str]


class CodeMerge(BaseModel):
    source_ids: list[str] = Field(min_length=1)  # merged into the code in the URL


class CodeSplit(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None
    color: str | None = Field(default=None, pattern=COLOR_PATTERN)
    annotation_ids: list[str] = Field(min_length=1)  # passages that move to the new code

    _check_name = field_validator("name")(_not_blank)


class AnnotationReassign(BaseModel):
    ids: list[str] = Field(min_length=1)
    code_id: str

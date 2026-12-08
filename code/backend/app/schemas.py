"""Request and response models for the QDAT HTTP API."""

from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    query: str
    top_k: int | None = None  # None returns every sentence above the threshold
    threshold: float = Field(default=0.0, ge=-1.0, le=1.0)
    # Upper end of the similarity range; results above it are left out.
    max_threshold: float = Field(default=1.0, ge=-1.0, le=1.0)


class DocumentSummary(BaseModel):
    id: str
    filename: str
    character_count: int
    sentence_count: int
    # How much coding the document has (accepted passages only, except suggestions).
    code_count: int = 0  # distinct codes with an accepted passage
    passage_count: int = 0  # accepted passages
    suggestion_count: int = 0  # pending AI suggestions
    coverage: float = 0.0  # share of characters inside an accepted passage, 0 to 1
    note_count: int = 0  # notes written about this document


class DocumentDetail(DocumentSummary):
    text: str


class SearchHit(BaseModel):
    document_id: str
    filename: str
    text: str
    start_char: int
    end_char: int
    similarity: float


class SearchResponse(BaseModel):
    query: str
    results: list[SearchHit]


class SummarySentence(BaseModel):
    index: int
    text: str
    start_char: int
    end_char: int


class DocumentSummaryText(BaseModel):
    """An extractive summary: the sentences that best represent a document."""

    document_id: str
    sentences: list[SummarySentence]


class HistoryStatus(BaseModel):
    can_undo: bool
    can_redo: bool
    undo_label: str | None = None
    redo_label: str | None = None


class HistoryResult(HistoryStatus):
    done: str | None = None  # label of the action that was undone or redone


class ProjectCreate(BaseModel):
    name: str


class ProjectUpdate(BaseModel):
    name: str


class ProjectOut(BaseModel):
    id: str
    name: str
    created_at: str


class ProjectList(BaseModel):
    active_id: str
    projects: list[ProjectOut]

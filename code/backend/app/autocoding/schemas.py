"""Request and response models for the autocoding API."""

from pydantic import BaseModel, Field, field_validator

from app.coding.schemas import COLOR_PATTERN, AnnotationOut, CodeOut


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


class ThemeRequest(BaseModel):
    document_ids: list[str] | None = None  # None means every document
    similarity_threshold: float = Field(0.55, gt=0.0, lt=1.0)
    n_clusters: int | None = Field(None, ge=2)  # when set, the threshold is ignored
    min_cluster_size: int = Field(3, ge=2)
    min_words: int = Field(4, ge=1)
    exclude_coded: bool = True
    max_themes: int = Field(20, ge=1, le=100)


class ThemeMemberOut(BaseModel):
    document_id: str
    filename: str
    start_char: int
    end_char: int
    text: str
    similarity: float


class ThemeOut(BaseModel):
    id: str
    label: str
    keywords: list[str]
    size: int
    exemplars: list[ThemeMemberOut]
    members: list[ThemeMemberOut]


class ThemeResponse(BaseModel):
    sentence_count: int  # sentences considered for clustering
    unclustered_count: int  # of those, sentences in no kept theme
    themes: list[ThemeOut]


class ThemeMemberRef(BaseModel):
    document_id: str
    start_char: int
    end_char: int
    similarity: float


class ThemeAccept(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None
    color: str | None = Field(default=None, pattern=COLOR_PATTERN)
    members: list[ThemeMemberRef] = Field(min_length=1)

    @field_validator("name")
    @classmethod
    def _not_blank(cls, name: str) -> str:
        if not name.strip():
            raise ValueError("Name must not be blank")
        return name


class ThemeAcceptResponse(BaseModel):
    code: CodeOut
    suggestions_created: int

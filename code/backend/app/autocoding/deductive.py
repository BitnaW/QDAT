"""Deductive autocoding: find the sentences that best match each existing code.

Each code is turned into a prototype vector (its definition plus any accepted
examples). Stored sentence vectors are compared with every prototype; the best
matches are saved as AI suggestions for the researcher to accept or reject.
Sentences are never re-embedded: their stored vectors are reused.
"""

from dataclasses import dataclass

import numpy as np

from app.coding.store import Code, CodingStore, UnknownCodeError
from app.embedding import EmbeddingService
from app.search import SentenceStore


class AutocodingError(ValueError):
    """Raised when autocoding cannot run, such as with no codes or documents."""


class UnknownDocumentError(LookupError):
    """Raised when a document id does not exist."""


@dataclass(frozen=True)
class Candidate:
    """A stored sentence that may receive a suggestion."""

    document_id: str
    start_char: int
    end_char: int
    text: str


@dataclass(frozen=True)
class Suggestion:
    """A sentence suggested for a code, with its similarity score."""

    code_id: str
    document_id: str
    start_char: int
    end_char: int
    text: str
    score: float


def definition_text(code: Code) -> str:
    """Return the text embedded to describe a code."""
    if code.description and code.description.strip():
        return f"{code.name}: {code.description}"
    return code.name


def build_prototype(
    definition_vector: list[float] | np.ndarray,
    example_vectors: list[list[float]] | np.ndarray,
) -> np.ndarray:
    """Average the definition and example vectors, then scale to length 1."""
    vectors = [np.asarray(definition_vector, dtype=np.float32)]
    vectors.extend(np.asarray(v, dtype=np.float32) for v in example_vectors)
    mean = np.mean(np.stack(vectors), axis=0)
    length = np.linalg.norm(mean)
    if length == 0:
        return mean
    return mean / length


def _overlaps(start_a: int, end_a: int, start_b: int, end_b: int) -> bool:
    return start_a < end_b and start_b < end_a


def select_suggestions(
    code_id: str,
    candidates: list[Candidate],
    scores: np.ndarray,
    coding_store: CodingStore,
    *,
    threshold: float,
    top_k: int | None,
) -> list[Suggestion]:
    """Pick the best candidates for one code, best first.

    Skips candidates below the threshold, those that overlap an annotation the
    code already has, and spans the researcher rejected before. Candidates are
    in upload and sentence order, so a stable sort breaks ties by that order.
    """
    existing: dict[str, list[tuple[int, int]]] = {}
    for annotation in coding_store.list_annotations(code_id=code_id):
        existing.setdefault(annotation.document_id, []).append(
            (annotation.start_char, annotation.end_char)
        )

    kept: list[Suggestion] = []
    for i in np.argsort(-scores, kind="stable"):
        if top_k is not None and len(kept) >= top_k:
            break
        score = float(scores[i])
        if score < threshold:
            break  # sorted best first, so nothing later passes either
        c = candidates[i]
        if any(
            _overlaps(start, end, c.start_char, c.end_char)
            for start, end in existing.get(c.document_id, [])
        ):
            continue
        if coding_store.is_rejected(code_id, c.document_id, c.start_char, c.end_char):
            continue
        kept.append(
            Suggestion(code_id, c.document_id, c.start_char, c.end_char, c.text, score)
        )
    return kept


def suggest_from_codebook(
    coding_store: CodingStore,
    sentence_store: SentenceStore,
    embedding_service: EmbeddingService,
    *,
    code_ids: list[str] | None,
    document_ids: list[str] | None,
    threshold: float,
    top_k_per_code: int | None,
) -> dict[str, list[Suggestion]]:
    """Suggest sentences for each selected code and save them as AI suggestions.

    Earlier unverified suggestions of the selected codes (within document_ids,
    if given) are replaced. Returns the kept suggestions per code id, in
    codebook order, best first.
    """
    all_codes = coding_store.list_codes()
    if not all_codes:
        raise AutocodingError("Create at least one code first")
    if code_ids is None:
        codes = all_codes
    else:
        for code_id in code_ids:
            if coding_store.get_code(code_id) is None:
                raise UnknownCodeError(f"Unknown code: {code_id}")
        wanted = set(code_ids)
        codes = [code for code in all_codes if code.id in wanted]

    if not any(d.sentences for d in sentence_store.list_documents()):
        raise AutocodingError("Upload documents first")
    if document_ids is not None:
        for document_id in document_ids:
            if sentence_store.get_document(document_id) is None:
                raise UnknownDocumentError(f"Unknown document: {document_id}")
    allowed = None if document_ids is None else set(document_ids)

    candidates: list[Candidate] = []
    vectors: list[list[float]] = []
    for document, sentence, vector in sentence_store.iter_sentences():
        if allowed is not None and document.id not in allowed:
            continue
        candidates.append(
            Candidate(document.id, sentence.start_char, sentence.end_char, sentence.text)
        )
        vectors.append(vector)

    prototypes = []
    for code in codes:
        definition_vector = embedding_service.embed_query(definition_text(code))
        examples = [
            a.selected_text for a in coding_store.list_annotations(code_id=code.id, verified=True)
        ]
        example_vectors = embedding_service.embed_text_units(examples) if examples else []
        prototypes.append(build_prototype(definition_vector, example_vectors))

    if candidates:
        sentence_matrix = np.asarray(vectors, dtype=np.float32)
        prototype_matrix = np.stack(prototypes).astype(np.float32)
        scores = sentence_matrix @ prototype_matrix.T  # (sentences, codes)
    else:
        scores = np.zeros((0, len(codes)), dtype=np.float32)

    results: dict[str, list[Suggestion]] = {}
    for column, code in enumerate(codes):
        coding_store.clear_suggestions(code.id, document_ids)
        kept = select_suggestions(
            code.id,
            candidates,
            scores[:, column],
            coding_store,
            threshold=threshold,
            top_k=top_k_per_code,
        )
        for s in kept:
            coding_store.add_annotation(
                s.document_id,
                s.code_id,
                s.start_char,
                s.end_char,
                s.text,
                confidence_score=s.score,
                is_ai_suggested=True,
                is_verified=False,
            )
        results[code.id] = kept
    return results

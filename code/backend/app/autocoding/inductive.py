"""Inductive autocoding: group stored sentences by meaning into candidate themes.

Sentences are clustered with average-linkage agglomerative clustering on their
stored (unit-length) vectors; nothing is re-embedded. Each theme is described
by TF-IDF keywords and the sentences closest to its centroid. The output only
depends on the stored data, so running twice gives identical themes.
"""

from dataclasses import dataclass

import numpy as np
from sklearn.cluster import AgglomerativeClustering
from sklearn.feature_extraction.text import TfidfVectorizer

from app.coding.store import CodingStore
from app.search import SentenceStore

MAX_CLUSTER_SENTENCES = 5000
EXEMPLAR_COUNT = 3
KEYWORD_COUNT = 3


class TooManySentencesError(ValueError):
    """Raised when there are more candidate sentences than can be clustered."""


class InvalidClusterCountError(ValueError):
    """Raised when more clusters are requested than there are sentences."""


@dataclass(frozen=True)
class ThemeMember:
    """A sentence in a theme."""

    document_id: str
    filename: str
    start_char: int
    end_char: int
    text: str
    similarity: float  # cosine similarity to the cluster centroid


@dataclass(frozen=True)
class Theme:
    """A group of sentences with similar meaning."""

    id: str  # "theme-1", "theme-2", ... by size, largest first
    label: str  # keywords joined with " / ", or "Theme N" if none
    keywords: list[str]  # up to 3
    size: int
    exemplars: list[ThemeMember]  # the members closest to the centroid
    members: list[ThemeMember]  # all members, highest similarity first


@dataclass(frozen=True)
class ThemeResult:
    """Themes found in one run, with how many sentences were considered."""

    sentence_count: int
    unclustered_count: int
    themes: list[Theme]


@dataclass(frozen=True)
class _Candidate:
    document_id: str
    filename: str
    start_char: int
    end_char: int
    text: str
    order: tuple[int, int]  # (document upload position, start_char)


def _candidates(
    sentence_store: SentenceStore,
    coding_store: CodingStore,
    document_ids: list[str] | None,
    min_words: int,
    exclude_coded: bool,
) -> tuple[list[_Candidate], list[list[float]]]:
    """Return the sentences to cluster and their stored vectors."""
    allowed = None if document_ids is None else set(document_ids)
    coded: dict[str, list[tuple[int, int]]] = {}
    if exclude_coded:
        for annotation in coding_store.list_annotations(verified=True):
            coded.setdefault(annotation.document_id, []).append(
                (annotation.start_char, annotation.end_char)
            )
    positions = {d.id: i for i, d in enumerate(sentence_store.list_documents())}

    candidates: list[_Candidate] = []
    vectors: list[list[float]] = []
    for document, sentence, vector in sentence_store.iter_sentences():
        if allowed is not None and document.id not in allowed:
            continue
        if len(sentence.text.split()) < min_words:
            continue
        if any(
            start < sentence.end_char and sentence.start_char < end
            for start, end in coded.get(document.id, [])
        ):
            continue
        candidates.append(
            _Candidate(
                document.id,
                document.filename,
                sentence.start_char,
                sentence.end_char,
                sentence.text,
                (positions[document.id], sentence.start_char),
            )
        )
        vectors.append(vector)
    return candidates, vectors


def _keywords(texts: list[str], clusters: list[list[int]]) -> list[list[str]]:
    """Return the top TF-IDF terms of each cluster's own sentences."""
    vectorizer = TfidfVectorizer(stop_words="english")
    try:
        matrix = vectorizer.fit_transform(texts)
    except ValueError:  # empty vocabulary, e.g. only stop words
        return [[] for _ in clusters]
    terms = vectorizer.get_feature_names_out()
    result = []
    for members in clusters:
        weights = np.asarray(matrix[members].mean(axis=0)).ravel()
        # Highest weight first; equal weights in alphabetical order.
        ranked = sorted(
            (i for i in range(len(terms)) if weights[i] > 0),
            key=lambda i: (-weights[i], terms[i]),
        )
        result.append([str(terms[i]) for i in ranked[:KEYWORD_COUNT]])
    return result


def find_themes(
    sentence_store: SentenceStore,
    coding_store: CodingStore,
    *,
    document_ids: list[str] | None = None,
    similarity_threshold: float = 0.55,
    n_clusters: int | None = None,
    min_cluster_size: int = 3,
    min_words: int = 4,
    exclude_coded: bool = True,
    max_themes: int = 20,
) -> ThemeResult:
    """Cluster stored sentences into themes, largest first.

    With n_clusters set, exactly that many clusters are formed; otherwise
    clusters stop merging once their average similarity would drop below
    similarity_threshold. Clusters smaller than min_cluster_size are dropped
    and counted as unclustered.
    """
    candidates, vectors = _candidates(
        sentence_store, coding_store, document_ids, min_words, exclude_coded
    )
    count = len(candidates)
    if count > MAX_CLUSTER_SENTENCES:
        raise TooManySentencesError(
            f"Too many sentences to cluster ({count}). Select fewer documents."
        )
    if count < 2:
        return ThemeResult(count, count, [])
    if n_clusters is not None and n_clusters > count:
        raise InvalidClusterCountError(
            f"n_clusters ({n_clusters}) is larger than the number of sentences ({count})"
        )

    matrix = np.asarray(vectors, dtype=np.float32)
    if n_clusters is not None:
        model = AgglomerativeClustering(
            n_clusters=n_clusters, metric="cosine", linkage="average"
        )
    else:
        model = AgglomerativeClustering(
            n_clusters=None,
            distance_threshold=1 - similarity_threshold,
            metric="cosine",
            linkage="average",
        )
    labels = model.fit_predict(matrix)

    groups: dict[int, list[int]] = {}
    for index, label in enumerate(labels):
        groups.setdefault(int(label), []).append(index)
    kept = [members for members in groups.values() if len(members) >= min_cluster_size]
    unclustered = count - sum(len(members) for members in kept)

    kept.sort(key=lambda members: (-len(members), min(candidates[i].order for i in members)))
    kept = kept[:max_themes]
    keywords = _keywords([c.text for c in candidates], kept)

    themes: list[Theme] = []
    for number, (members, words) in enumerate(zip(kept, keywords), start=1):
        centroid = matrix[members].mean(axis=0)
        length = np.linalg.norm(centroid)
        if length > 0:
            centroid = centroid / length
        # Clip float32 rounding so a similarity never shows as 1.0000001.
        similarities = np.clip(matrix[members] @ centroid, -1.0, 1.0)
        # Highest similarity first; ties in upload order, then start_char.
        ranked = sorted(
            zip(members, similarities),
            key=lambda pair: (-float(pair[1]), candidates[pair[0]].order),
        )
        theme_members = [
            ThemeMember(
                candidates[i].document_id,
                candidates[i].filename,
                candidates[i].start_char,
                candidates[i].end_char,
                candidates[i].text,
                float(similarity),
            )
            for i, similarity in ranked
        ]
        themes.append(
            Theme(
                id=f"theme-{number}",
                label=" / ".join(words) if words else f"Theme {number}",
                keywords=words,
                size=len(members),
                exemplars=theme_members[:EXEMPLAR_COUNT],
                members=theme_members,
            )
        )
    return ThemeResult(count, unclustered, themes)

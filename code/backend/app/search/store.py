"""Store of embedded sentences, saved in the SQLite database.

Documents and vectors are also kept in memory so search stays fast; the
database is read once at startup and written on every change.
"""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass

from app.db import Database, pack_vector, unpack_vector
from app.parser import Sentence


@dataclass(frozen=True)
class StoredDocument:
    """An uploaded document and its sentences."""

    id: str
    filename: str
    text: str
    sentences: list[Sentence]


@dataclass(frozen=True)
class SearchResult:
    """A stored sentence that matched a search, with its similarity score."""

    document_id: str
    filename: str
    text: str
    start_char: int
    end_char: int
    similarity: float


class SentenceStore:
    """Holds embedded sentences and finds the ones closest to a query vector."""

    def __init__(self, db: Database | None = None) -> None:
        """Load saved documents from db. Without one, use a throwaway in-memory database."""
        self._db = db if db is not None else Database()
        self._documents: dict[str, StoredDocument] = {}
        self._vectors: dict[str, list[list[float]]] = {}
        self._load()

    @property
    def db(self) -> Database:
        """The database this store saves to."""
        return self._db

    def reload(self) -> None:
        """Read everything from the database again, for example after an undo."""
        self._documents = {}
        self._vectors = {}
        self._load()

    def _load(self) -> None:
        rows = self._db.query(
            "SELECT d.id, d.filename, d.text, s.idx, s.text AS sentence, "
            "s.start_char, s.end_char, s.embedding "
            "FROM documents d LEFT JOIN sentences s ON s.document_id = d.id "
            "ORDER BY d.position, s.idx"
        )
        for row in rows:
            document = self._documents.get(row["id"])
            if document is None:
                document = StoredDocument(row["id"], row["filename"], row["text"], [])
                self._documents[document.id] = document
                self._vectors[document.id] = []
            if row["idx"] is None:
                continue
            document.sentences.append(
                Sentence(row["idx"], row["sentence"], row["start_char"], row["end_char"])
            )
            self._vectors[document.id].append(unpack_vector(row["embedding"]))

    def add_document(
        self,
        filename: str,
        text: str,
        sentences: list[Sentence],
        vectors: list[list[float]],
    ) -> StoredDocument:
        """Store a document with one vector per sentence, in order."""
        if len(sentences) != len(vectors):
            raise ValueError("Each sentence needs exactly one vector")
        document = StoredDocument(uuid.uuid4().hex, filename, text, list(sentences))
        with self._db.transaction() as conn:
            conn.execute(
                "INSERT INTO documents (id, filename, text) VALUES (?, ?, ?)",
                (document.id, filename, text),
            )
            conn.executemany(
                "INSERT INTO sentences "
                "(document_id, idx, text, start_char, end_char, embedding) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (document.id, s.index, s.text, s.start_char, s.end_char, pack_vector(v))
                    for s, v in zip(sentences, vectors)
                ],
            )
        self._documents[document.id] = document
        self._vectors[document.id] = vectors
        return document

    def list_documents(self) -> list[StoredDocument]:
        """Return every stored document in upload order."""
        return list(self._documents.values())

    def get_document(self, document_id: str) -> StoredDocument | None:
        """Return one document, or None if the id is unknown."""
        return self._documents.get(document_id)

    def delete_document(self, document_id: str) -> bool:
        """Remove a document and its sentences. Returns False if the id is unknown."""
        if document_id not in self._documents:
            return False
        with self._db.transaction() as conn:
            # Sentences go too: their foreign key cascades.
            conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
        del self._documents[document_id]
        del self._vectors[document_id]
        return True

    def summarize(self, document_id: str, max_sentences: int = 3) -> list[Sentence]:
        """Pick the sentences that best represent a document, in reading order.

        This is an extractive summary: it scores every sentence against the
        average meaning (mean vector) of the whole document and keeps the
        closest ones. Nothing is generated, so every line is a real quote.
        """
        document = self._documents.get(document_id)
        if document is None:
            raise KeyError(document_id)
        vectors = self._vectors[document_id]
        if not vectors:
            return []
        dims = len(vectors[0])
        centre = [sum(v[i] for v in vectors) / len(vectors) for i in range(dims)]
        scored = sorted(
            zip(document.sentences, vectors),
            key=lambda pair: sum(a * b for a, b in zip(centre, pair[1])),
            reverse=True,
        )
        chosen = [sentence for sentence, _ in scored[:max_sentences]]
        return sorted(chosen, key=lambda sentence: sentence.index)

    def iter_sentences(self) -> Iterator[tuple[StoredDocument, Sentence, list[float]]]:
        """Yield every stored sentence with its document and vector.

        Documents come in upload order and sentences in index order.
        """
        for document in self._documents.values():
            vectors = self._vectors[document.id]
            for sentence, vector in zip(document.sentences, vectors):
                yield document, sentence, vector

    def search(
        self,
        query_vector: list[float],
        top_k: int | None,
        threshold: float = 0.0,
        max_similarity: float = 1.0,
    ) -> list[SearchResult]:
        """Return the sentences most similar to the query vector, best first.

        top_k limits how many are returned; None returns all of them.

        Only sentences with threshold <= similarity <= max_similarity are kept.

        Vectors are length 1, so the dot product equals cosine similarity.
        """
        scored: list[SearchResult] = []
        for document in self._documents.values():
            vectors = self._vectors[document.id]
            for sentence, vector in zip(document.sentences, vectors):
                similarity = sum(a * b for a, b in zip(query_vector, vector))
                if similarity < threshold or similarity > max_similarity:
                    continue
                scored.append(
                    SearchResult(
                        document.id,
                        document.filename,
                        sentence.text,
                        sentence.start_char,
                        sentence.end_char,
                        similarity,
                    )
                )
        scored.sort(key=lambda result: result.similarity, reverse=True)
        return scored[:top_k]

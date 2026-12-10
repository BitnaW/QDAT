"""Store of codes and annotations, saved in the SQLite database.

Codes and annotations are also kept in memory; the database is read once at
startup and written on every change.
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.db import Database

# Default code colors, used in turn. The first four match the mock codebook UI.
PALETTE = [
    "#2f7f78",
    "#a9683d",
    "#7862a5",
    "#4b72a6",
    "#981e32",
    "#5b7f2f",
    "#b5892b",
    "#3f6f8f",
]

_CODE_FIELDS = {"name", "description", "color", "parent_id"}

# Marks an argument that was not passed, so None can mean "clear this field".
_UNSET = object()


class UnknownCodeError(LookupError):
    """Raised when a code id does not exist."""


class UnknownAnnotationError(LookupError):
    """Raised when an annotation id does not exist."""


class DuplicateCodeError(ValueError):
    """Raised when a sibling code already has the same name."""


class InvalidParentError(ValueError):
    """Raised when a code would become its own parent or descendant."""


def _new_id() -> str:
    return uuid.uuid4().hex


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Code:
    """A qualitative code in the codebook."""

    id: str
    name: str
    description: str | None
    color: str
    parent_id: str | None
    is_ai_generated: bool
    created_at: datetime = field(default_factory=_now)


@dataclass
class Annotation:
    """A span of a document tagged with a code."""

    id: str
    document_id: str
    code_id: str
    start_char: int  # inclusive
    end_char: int  # exclusive
    selected_text: str
    confidence_score: float
    is_ai_suggested: bool
    is_verified: bool
    notes: str | None
    created_at: datetime = field(default_factory=_now)


@dataclass
class DocumentStats:
    """Coding totals for one document; spans are its accepted passages."""

    code_count: int = 0
    passage_count: int = 0
    suggestion_count: int = 0
    spans: list[tuple[int, int]] = field(default_factory=list)


def covered_characters(spans: list[tuple[int, int]]) -> int:
    """Characters covered by at least one [start, end) span, overlaps counted once."""
    total = 0
    current_end = None
    start = None
    for s, e in sorted(spans):
        if current_end is None or s > current_end:
            if current_end is not None:
                total += current_end - start
            start, current_end = s, e
        else:
            current_end = max(current_end, e)
    if current_end is not None:
        total += current_end - start
    return total


def _clamp(value: float) -> float:
    """Limit a score to the range 0..1."""
    return max(0.0, min(1.0, float(value)))


class CodingStore:
    """Holds the codebook and every annotation made with it."""

    def __init__(self, db: Database | None = None) -> None:
        """Load saved data from db. Without one, use a throwaway in-memory database."""
        self._db = db if db is not None else Database()
        self._codes: dict[str, Code] = {}
        self._annotations: dict[str, Annotation] = {}
        self._codes_created = 0
        # Position of each document the first time it was annotated.
        self._document_order: dict[str, int] = {}
        self._rejected: set[tuple[str, str, int, int]] = set()
        self._load()

    @property
    def db(self) -> Database:
        """The database this store saves to."""
        return self._db

    def reload(self) -> None:
        """Read everything from the database again, for example after an undo."""
        self._codes = {}
        self._annotations = {}
        self._document_order = {}
        self._rejected = set()
        self._load()

    def _load(self) -> None:
        db = self._db
        for r in db.query("SELECT * FROM codes ORDER BY position"):
            self._codes[r["id"]] = Code(
                r["id"],
                r["name"],
                r["description"],
                r["color"],
                r["parent_id"],
                bool(r["is_ai_generated"]),
                datetime.fromisoformat(r["created_at"]),
            )
        for r in db.query("SELECT * FROM annotations ORDER BY position"):
            self._annotations[r["id"]] = Annotation(
                r["id"],
                r["document_id"],
                r["code_id"],
                r["start_char"],
                r["end_char"],
                r["selected_text"],
                r["confidence_score"],
                bool(r["is_ai_suggested"]),
                bool(r["is_verified"]),
                r["notes"],
                datetime.fromisoformat(r["created_at"]),
            )
        for r in db.query("SELECT * FROM annotation_document_order"):
            self._document_order[r["document_id"]] = r["position"]
        for r in db.query("SELECT * FROM rejected_spans"):
            self._rejected.add(
                (r["code_id"], r["document_id"], r["start_char"], r["end_char"])
            )
        self._codes_created = int(db.get_meta("codes_created", str(len(self._codes))))

    # Codes

    def create_code(
        self,
        name: str,
        description: str | None = None,
        color: str | None = None,
        parent_id: str | None = None,
        is_ai_generated: bool = False,
    ) -> Code:
        """Add a code. Its name must be unique among its siblings."""
        name = self._clean_name(name)
        if parent_id is not None and parent_id not in self._codes:
            raise UnknownCodeError(f"Unknown parent code: {parent_id}")
        self._check_unique(name, parent_id)
        if color is None:
            color = PALETTE[self._codes_created % len(PALETTE)]
        code = Code(_new_id(), name, description, color, parent_id, is_ai_generated)
        with self._db.transaction() as conn:
            conn.execute(
                "INSERT INTO codes (id, name, description, color, parent_id, "
                "is_ai_generated, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    code.id,
                    code.name,
                    code.description,
                    code.color,
                    code.parent_id,
                    int(code.is_ai_generated),
                    code.created_at.isoformat(),
                ),
            )
            self._db.set_meta(conn, "codes_created", str(self._codes_created + 1))
        self._codes[code.id] = code
        self._codes_created += 1
        return code

    def list_codes(self) -> list[Code]:
        """Return every code in creation order."""
        return list(self._codes.values())

    def get_code(self, code_id: str) -> Code | None:
        """Return one code, or None if the id is unknown."""
        return self._codes.get(code_id)

    def update_code(self, code_id: str, **changes) -> Code:
        """Change any of name, description, color and parent_id."""
        code = self._require_code(code_id)
        unknown = set(changes) - _CODE_FIELDS
        if unknown:
            raise TypeError(f"Cannot update fields: {', '.join(sorted(unknown))}")

        name = self._clean_name(changes["name"]) if "name" in changes else code.name
        parent_id = changes.get("parent_id", code.parent_id)
        if parent_id is not None:
            if parent_id not in self._codes:
                raise UnknownCodeError(f"Unknown parent code: {parent_id}")
            if parent_id == code_id or parent_id in self._descendants(code_id):
                raise InvalidParentError(
                    "A code cannot be moved under itself or one of its children"
                )
        self._check_unique(name, parent_id, ignore_id=code_id)

        description = changes.get("description", code.description)
        color = changes["color"] if changes.get("color") is not None else code.color
        with self._db.transaction() as conn:
            conn.execute(
                "UPDATE codes SET name = ?, description = ?, color = ?, parent_id = ? "
                "WHERE id = ?",
                (name, description, color, parent_id, code_id),
            )
        code.name = name
        code.parent_id = parent_id
        code.description = description
        code.color = color
        return code

    def delete_code(self, code_id: str, move_to: str | None = None) -> list[str]:
        """Delete a code, its descendants and all their annotations.

        With move_to, the annotations are first moved to that code instead of
        being deleted. Returns the ids of the deleted codes.
        """
        self._require_code(code_id)
        deleted = [code_id, *self._descendants(code_id)]
        doomed = set(deleted)
        if move_to is not None:
            self._require_code(move_to)
            if move_to in doomed:
                raise InvalidParentError(
                    "Passages cannot be moved to the code being deleted or its children"
                )
        marks = ", ".join("?" * len(deleted))
        with self._db.transaction() as conn:
            if move_to is not None:
                moving = [a.id for a in self._annotations.values() if a.code_id in doomed]
                self._move_annotations(conn, moving, move_to)
            conn.execute(f"DELETE FROM annotations WHERE code_id IN ({marks})", deleted)
            conn.execute(f"DELETE FROM codes WHERE id IN ({marks})", deleted)
        for cid in deleted:
            del self._codes[cid]
        self._annotations = {
            aid: a for aid, a in self._annotations.items() if a.code_id not in doomed
        }
        return deleted

    def merge_codes(self, target_id: str, source_ids: list[str]) -> Code:
        """Merge source codes into the target code.

        Every annotation of a source moves to the target (a span the target
        already has is kept once, accepted if either copy was), child codes of
        a source move under the target, and the sources are deleted.
        """
        target = self._require_code(target_id)
        sources = list(dict.fromkeys(source_ids))
        if not sources:
            raise ValueError("Choose at least one code to merge")
        for source_id in sources:
            self._require_code(source_id)
            if source_id == target_id:
                raise InvalidParentError("A code cannot be merged into itself")
            if target_id in self._descendants(source_id):
                raise InvalidParentError(
                    "A code cannot be merged into one of its own child codes"
                )
        doomed = set(sources)
        # Children of the sources that are not merged themselves move to the target.
        orphans = [
            c for c in self._codes.values() if c.parent_id in doomed and c.id not in doomed
        ]
        taken = {
            c.name.casefold()
            for c in self._codes.values()
            if c.parent_id == target_id and c.id not in doomed
        }
        for child in orphans:
            if child.name.casefold() in taken:
                raise DuplicateCodeError(
                    f"{target.name!r} already has a child code named {child.name!r}"
                )
            taken.add(child.name.casefold())
        moving = [a.id for a in self._annotations.values() if a.code_id in doomed]
        marks = ", ".join("?" * len(sources))
        with self._db.transaction() as conn:
            self._move_annotations(conn, moving, target_id)
            for child in orphans:
                conn.execute(
                    "UPDATE codes SET parent_id = ? WHERE id = ?", (target_id, child.id)
                )
            conn.execute(
                "INSERT OR IGNORE INTO rejected_spans "
                "(code_id, document_id, start_char, end_char) "
                f"SELECT ?, document_id, start_char, end_char FROM rejected_spans "
                f"WHERE code_id IN ({marks})",
                (target_id, *sources),
            )
            conn.execute(f"DELETE FROM rejected_spans WHERE code_id IN ({marks})", sources)
            conn.execute(f"DELETE FROM codes WHERE id IN ({marks})", sources)
        for child in orphans:
            child.parent_id = target_id
        self._rejected = {
            (target_id if span[0] in doomed else span[0], *span[1:]) for span in self._rejected
        }
        for source_id in sources:
            del self._codes[source_id]
        return target

    def split_code(
        self,
        code_id: str,
        annotation_ids: list[str],
        name: str,
        description: str | None = None,
        color: str | None = None,
    ) -> Code:
        """Move some of a code's annotations to a new code next to it.

        The new code gets the same parent as the original.
        """
        code = self._require_code(code_id)
        if not annotation_ids:
            raise ValueError("Choose at least one passage for the new code")
        for annotation_id in annotation_ids:
            if self._require_annotation(annotation_id).code_id != code_id:
                raise ValueError("Only passages of the code being split can be moved")
        new_code = self.create_code(name, description, color, code.parent_id)
        with self._db.transaction() as conn:
            self._move_annotations(conn, annotation_ids, new_code.id)
        return new_code

    def reassign_annotations(self, annotation_ids: list[str], code_id: str) -> list[str]:
        """Move annotations to another code. Returns the ids that do not exist."""
        self._require_code(code_id)
        found = [aid for aid in annotation_ids if aid in self._annotations]
        missing = [aid for aid in annotation_ids if aid not in self._annotations]
        with self._db.transaction() as conn:
            self._move_annotations(conn, found, code_id)
        return missing

    def _move_annotations(self, conn, annotation_ids: list[str], target_id: str) -> None:
        """Give annotations to another code, inside the caller's transaction.

        If the target already has the same span, the moved copy is dropped and
        the remaining one is accepted when either of them was.
        """
        existing = {
            (a.document_id, a.start_char, a.end_char): a
            for a in self._annotations.values()
            if a.code_id == target_id
        }
        for annotation_id in dict.fromkeys(annotation_ids):
            annotation = self._annotations[annotation_id]
            if annotation.code_id == target_id:
                continue
            key = (annotation.document_id, annotation.start_char, annotation.end_char)
            kept = existing.get(key)
            if kept is None:
                conn.execute(
                    "UPDATE annotations SET code_id = ? WHERE id = ?", (target_id, annotation_id)
                )
                annotation.code_id = target_id
                existing[key] = annotation
                continue
            if annotation.is_verified and not kept.is_verified:
                conn.execute("UPDATE annotations SET is_verified = 1 WHERE id = ?", (kept.id,))
                kept.is_verified = True
            conn.execute("DELETE FROM annotations WHERE id = ?", (annotation_id,))
            del self._annotations[annotation_id]

    # Annotations

    def add_annotation(
        self,
        document_id: str,
        code_id: str,
        start_char: int,
        end_char: int,
        selected_text: str,
        *,
        confidence_score: float = 1.0,
        is_ai_suggested: bool = False,
        is_verified: bool = True,
        notes: str | None = None,
    ) -> Annotation:
        """Tag a span of a document with a code."""
        self._require_code(code_id)
        annotation = Annotation(
            _new_id(),
            document_id,
            code_id,
            start_char,
            end_char,
            selected_text,
            _clamp(confidence_score),
            is_ai_suggested,
            is_verified,
            notes,
        )
        new_document = document_id not in self._document_order
        next_position = max(self._document_order.values(), default=-1) + 1
        with self._db.transaction() as conn:
            conn.execute(
                "INSERT INTO annotations (id, document_id, code_id, start_char, "
                "end_char, selected_text, confidence_score, is_ai_suggested, "
                "is_verified, notes, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    annotation.id,
                    document_id,
                    code_id,
                    start_char,
                    end_char,
                    selected_text,
                    annotation.confidence_score,
                    int(is_ai_suggested),
                    int(is_verified),
                    notes,
                    annotation.created_at.isoformat(),
                ),
            )
            if new_document:
                conn.execute(
                    "INSERT INTO annotation_document_order (document_id, position) "
                    "VALUES (?, ?)",
                    (document_id, next_position),
                )
        self._annotations[annotation.id] = annotation
        if new_document:
            self._document_order[document_id] = next_position
        return annotation

    def list_annotations(
        self,
        document_id: str | None = None,
        code_id: str | None = None,
        verified: bool | None = None,
    ) -> list[Annotation]:
        """Return matching annotations, grouped by document and sorted by start_char.

        Filters set to None are ignored; the others must all match.
        """
        matches = [
            a
            for a in self._annotations.values()
            if (document_id is None or a.document_id == document_id)
            and (code_id is None or a.code_id == code_id)
            and (verified is None or a.is_verified == verified)
        ]
        matches.sort(key=lambda a: (self._document_order[a.document_id], a.start_char))
        return matches

    def get_annotation(self, annotation_id: str) -> Annotation | None:
        """Return one annotation, or None if the id is unknown."""
        return self._annotations.get(annotation_id)

    def update_annotation(
        self,
        annotation_id: str,
        *,
        is_verified: bool | None = None,
        notes=_UNSET,
    ) -> Annotation:
        """Change only the fields that are passed. notes=None clears the notes."""
        annotation = self._require_annotation(annotation_id)
        new_verified = annotation.is_verified if is_verified is None else is_verified
        new_notes = annotation.notes if notes is _UNSET else notes
        with self._db.transaction() as conn:
            conn.execute(
                "UPDATE annotations SET is_verified = ?, notes = ? WHERE id = ?",
                (int(new_verified), new_notes, annotation_id),
            )
        annotation.is_verified = new_verified
        annotation.notes = new_notes
        return annotation

    def delete_annotation(self, annotation_id: str) -> None:
        """Remove an annotation without remembering it."""
        self._require_annotation(annotation_id)
        with self._db.transaction() as conn:
            conn.execute("DELETE FROM annotations WHERE id = ?", (annotation_id,))
        del self._annotations[annotation_id]

    def reject_annotation(self, annotation_id: str) -> None:
        """Remove an annotation and remember its span so it is not suggested again."""
        annotation = self._require_annotation(annotation_id)
        span = (
            annotation.code_id,
            annotation.document_id,
            annotation.start_char,
            annotation.end_char,
        )
        with self._db.transaction() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO rejected_spans "
                "(code_id, document_id, start_char, end_char) VALUES (?, ?, ?, ?)",
                span,
            )
            conn.execute("DELETE FROM annotations WHERE id = ?", (annotation_id,))
        self._rejected.add(span)
        del self._annotations[annotation_id]

    def remove_document(self, document_id: str) -> int:
        """Forget every annotation and rejected span of a deleted document.

        Returns how many annotations were removed.
        """
        doomed = [a.id for a in self._annotations.values() if a.document_id == document_id]
        with self._db.transaction() as conn:
            conn.execute("DELETE FROM annotations WHERE document_id = ?", (document_id,))
            conn.execute("DELETE FROM rejected_spans WHERE document_id = ?", (document_id,))
            conn.execute(
                "DELETE FROM annotation_document_order WHERE document_id = ?",
                (document_id,),
            )
        for aid in doomed:
            del self._annotations[aid]
        self._rejected = {span for span in self._rejected if span[1] != document_id}
        self._document_order.pop(document_id, None)
        return len(doomed)

    def is_rejected(
        self, code_id: str, document_id: str, start_char: int, end_char: int
    ) -> bool:
        """Return True if this code was rejected for this span before."""
        return (code_id, document_id, start_char, end_char) in self._rejected

    def clear_suggestions(
        self, code_id: str, document_ids: list[str] | None = None
    ) -> int:
        """Delete a code's unreviewed AI suggestions. Returns how many were deleted.

        If document_ids is given, only suggestions in those documents are deleted.
        """
        allowed = None if document_ids is None else set(document_ids)
        doomed = [
            a.id
            for a in self._annotations.values()
            if a.code_id == code_id
            and a.is_ai_suggested
            and not a.is_verified
            and (allowed is None or a.document_id in allowed)
        ]
        with self._db.transaction() as conn:
            conn.executemany(
                "DELETE FROM annotations WHERE id = ?", [(aid,) for aid in doomed]
            )
        for aid in doomed:
            del self._annotations[aid]
        return len(doomed)

    def counts(self, code_id: str) -> tuple[int, int]:
        """Return (verified_count, suggested_count) for a code."""
        verified = suggested = 0
        for a in self._annotations.values():
            if a.code_id != code_id:
                continue
            if a.is_verified:
                verified += 1
            else:
                suggested += 1
        return verified, suggested

    def document_stats(self) -> dict[str, DocumentStats]:
        """Coding totals for every coded document, from one pass over annotations."""
        stats: dict[str, DocumentStats] = {}
        codes: dict[str, set[str]] = {}
        for a in self._annotations.values():
            st = stats.setdefault(a.document_id, DocumentStats())
            if a.is_verified:
                st.passage_count += 1
                st.spans.append((a.start_char, a.end_char))
                codes.setdefault(a.document_id, set()).add(a.code_id)
            else:
                st.suggestion_count += 1
        for doc_id, ids in codes.items():
            stats[doc_id].code_count = len(ids)
        return stats

    # Helpers

    def _require_code(self, code_id: str) -> Code:
        code = self._codes.get(code_id)
        if code is None:
            raise UnknownCodeError(f"Unknown code: {code_id}")
        return code

    def _require_annotation(self, annotation_id: str) -> Annotation:
        annotation = self._annotations.get(annotation_id)
        if annotation is None:
            raise UnknownAnnotationError(f"Unknown annotation: {annotation_id}")
        return annotation

    @staticmethod
    def _clean_name(name: str) -> str:
        name = name.strip()
        if not name:
            raise ValueError("Code name is empty")
        return name

    def _check_unique(
        self, name: str, parent_id: str | None, ignore_id: str | None = None
    ) -> None:
        """Raise DuplicateCodeError if a sibling already uses this name."""
        folded = name.casefold()
        for other in self._codes.values():
            if (
                other.id != ignore_id
                and other.parent_id == parent_id
                and other.name.casefold() == folded
            ):
                raise DuplicateCodeError(
                    f"A code named {other.name!r} already exists at this level"
                )

    def _descendants(self, code_id: str) -> list[str]:
        """Return the ids of every code below this one, parents before children."""
        found: list[str] = []
        frontier = [code_id]
        while frontier:
            current = frontier.pop(0)
            for code in self._codes.values():
                if code.parent_id == current:
                    found.append(code.id)
                    frontier.append(code.id)
        return found

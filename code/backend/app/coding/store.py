"""In-memory store of codes and annotations. Nothing is saved between runs.

Field names match the planned Postgres `codes` and `annotations` tables.
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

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


def _clamp(value: float) -> float:
    """Limit a score to the range 0..1."""
    return max(0.0, min(1.0, float(value)))


class CodingStore:
    """Holds the codebook and every annotation made with it."""

    def __init__(self) -> None:
        self._codes: dict[str, Code] = {}
        self._annotations: dict[str, Annotation] = {}
        self._codes_created = 0
        # Position of each document the first time it was annotated.
        self._document_order: dict[str, int] = {}
        self._rejected: set[tuple[str, str, int, int]] = set()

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

        code.name = name
        code.parent_id = parent_id
        if "description" in changes:
            code.description = changes["description"]
        if changes.get("color") is not None:
            code.color = changes["color"]
        return code

    def delete_code(self, code_id: str) -> list[str]:
        """Delete a code, its descendants and all their annotations.

        Returns the ids of the deleted codes.
        """
        self._require_code(code_id)
        deleted = [code_id, *self._descendants(code_id)]
        doomed = set(deleted)
        for cid in deleted:
            del self._codes[cid]
        self._annotations = {
            aid: a for aid, a in self._annotations.items() if a.code_id not in doomed
        }
        return deleted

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
        self._annotations[annotation.id] = annotation
        self._document_order.setdefault(document_id, len(self._document_order))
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
        if is_verified is not None:
            annotation.is_verified = is_verified
        if notes is not _UNSET:
            annotation.notes = notes
        return annotation

    def delete_annotation(self, annotation_id: str) -> None:
        """Remove an annotation without remembering it."""
        self._require_annotation(annotation_id)
        del self._annotations[annotation_id]

    def reject_annotation(self, annotation_id: str) -> None:
        """Remove an annotation and remember its span so it is not suggested again."""
        annotation = self._require_annotation(annotation_id)
        self._rejected.add(
            (
                annotation.code_id,
                annotation.document_id,
                annotation.start_char,
                annotation.end_char,
            )
        )
        del self._annotations[annotation_id]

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

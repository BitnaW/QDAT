"""Unit tests for CodingStore and SentenceStore.iter_sentences."""

import pytest

from app.coding import (
    PALETTE,
    CodingStore,
    DuplicateCodeError,
    InvalidParentError,
    UnknownAnnotationError,
    UnknownCodeError,
)
from app.parser import Sentence
from app.search import SentenceStore


@pytest.fixture
def store() -> CodingStore:
    return CodingStore()


def test_create_list_get_code(store):
    a = store.create_code("  Access  ", description="Getting online")
    b = store.create_code("Cost")
    assert a.name == "Access"
    assert a.description == "Getting online"
    assert a.parent_id is None and a.is_ai_generated is False
    assert len(a.id) == 32
    assert a.created_at.tzinfo is not None
    assert store.list_codes() == [a, b]
    assert store.get_code(a.id) is a
    assert store.get_code("nope") is None


def test_default_colors_follow_palette(store):
    codes = [store.create_code(f"Code {i}") for i in range(len(PALETTE) + 1)]
    assert [c.color for c in codes] == PALETTE + [PALETTE[0]]
    assert store.create_code("Custom", color="#000000").color == "#000000"


def test_palette_counts_deleted_codes(store):
    first = store.create_code("One")
    store.delete_code(first.id)
    assert store.create_code("Two").color == PALETTE[1]


def test_duplicate_name_is_case_insensitive_within_parent(store):
    parent = store.create_code("Access")
    store.create_code("Cost")
    with pytest.raises(DuplicateCodeError):
        store.create_code("cost")
    # Same name under a different parent is fine.
    child = store.create_code("Cost", parent_id=parent.id)
    assert child.parent_id == parent.id
    with pytest.raises(DuplicateCodeError):
        store.create_code("COST", parent_id=parent.id)


def test_unknown_parent(store):
    with pytest.raises(UnknownCodeError):
        store.create_code("Orphan", parent_id="missing")


def test_update_code(store):
    parent = store.create_code("Parent")
    code = store.create_code("Child", description="old")
    updated = store.update_code(
        code.id, name=" Renamed ", description=None, color="#123456", parent_id=parent.id
    )
    assert updated.name == "Renamed"
    assert updated.description is None
    assert updated.color == "#123456"
    assert updated.parent_id == parent.id
    store.update_code(code.id, parent_id=None)
    assert code.parent_id is None


def test_update_code_keeps_own_name_and_checks_duplicates(store):
    a = store.create_code("Access")
    store.create_code("Cost")
    store.update_code(a.id, name="ACCESS")
    assert a.name == "ACCESS"
    with pytest.raises(DuplicateCodeError):
        store.update_code(a.id, name="cost")


def test_update_code_rejects_cycles(store):
    root = store.create_code("Root")
    child = store.create_code("Child", parent_id=root.id)
    grandchild = store.create_code("Grandchild", parent_id=child.id)
    with pytest.raises(InvalidParentError):
        store.update_code(root.id, parent_id=root.id)
    with pytest.raises(InvalidParentError):
        store.update_code(root.id, parent_id=grandchild.id)
    with pytest.raises(UnknownCodeError):
        store.update_code("missing", name="x")
    with pytest.raises(UnknownCodeError):
        store.update_code(root.id, parent_id="missing")


def test_delete_code_cascades(store):
    root = store.create_code("Root")
    child = store.create_code("Child", parent_id=root.id)
    grandchild = store.create_code("Grandchild", parent_id=child.id)
    other = store.create_code("Other")
    store.add_annotation("d1", root.id, 0, 5, "hello")
    store.add_annotation("d1", grandchild.id, 6, 10, "world")
    kept = store.add_annotation("d1", other.id, 0, 5, "hello")

    deleted = store.delete_code(root.id)

    assert set(deleted) == {root.id, child.id, grandchild.id}
    assert store.list_codes() == [other]
    assert store.list_annotations() == [kept]
    with pytest.raises(UnknownCodeError):
        store.delete_code(root.id)


def test_add_annotation(store):
    code = store.create_code("Access")
    manual = store.add_annotation("d1", code.id, 0, 5, "hello", notes="n")
    assert manual.is_ai_suggested is False
    assert manual.is_verified is True
    assert manual.confidence_score == 1.0
    assert manual.notes == "n"
    high = store.add_annotation(
        "d1", code.id, 0, 5, "hello", confidence_score=1.7, is_ai_suggested=True, is_verified=False
    )
    low = store.add_annotation("d1", code.id, 0, 5, "hello", confidence_score=-0.2)
    assert high.confidence_score == 1.0
    assert low.confidence_score == 0.0
    with pytest.raises(UnknownCodeError):
        store.add_annotation("d1", "missing", 0, 5, "hello")


def test_list_annotations_filters_and_order(store):
    a = store.create_code("A")
    b = store.create_code("B")
    d2_late = store.add_annotation("d2", a.id, 50, 60, "x")
    d1_late = store.add_annotation("d1", a.id, 30, 40, "x")
    d1_early = store.add_annotation("d1", b.id, 0, 10, "x", is_ai_suggested=True, is_verified=False)
    d2_early = store.add_annotation("d2", b.id, 5, 8, "x")

    # d2 was annotated first, so its annotations come first.
    assert store.list_annotations() == [d2_early, d2_late, d1_early, d1_late]
    assert store.list_annotations(document_id="d1") == [d1_early, d1_late]
    assert store.list_annotations(code_id=b.id) == [d2_early, d1_early]
    assert store.list_annotations(verified=False) == [d1_early]
    assert store.list_annotations(document_id="d2", code_id=a.id, verified=True) == [d2_late]


def test_update_annotation_only_changes_what_is_passed(store):
    code = store.create_code("A")
    ann = store.add_annotation("d1", code.id, 0, 5, "x", is_verified=False, notes="keep")
    store.update_annotation(ann.id, is_verified=True)
    assert ann.is_verified is True and ann.notes == "keep"
    store.update_annotation(ann.id, notes="changed")
    assert ann.notes == "changed" and ann.is_verified is True
    store.update_annotation(ann.id, notes=None)
    assert ann.notes is None
    with pytest.raises(UnknownAnnotationError):
        store.update_annotation("missing", is_verified=True)


def test_delete_does_not_remember_but_reject_does(store):
    code = store.create_code("A")
    deleted = store.add_annotation("d1", code.id, 0, 5, "x")
    store.delete_annotation(deleted.id)
    assert store.get_annotation(deleted.id) is None
    assert not store.is_rejected(code.id, "d1", 0, 5)

    rejected = store.add_annotation("d1", code.id, 6, 9, "y", is_ai_suggested=True, is_verified=False)
    store.reject_annotation(rejected.id)
    assert store.get_annotation(rejected.id) is None
    assert store.is_rejected(code.id, "d1", 6, 9)
    assert not store.is_rejected(code.id, "d2", 6, 9)

    with pytest.raises(UnknownAnnotationError):
        store.delete_annotation(deleted.id)
    with pytest.raises(UnknownAnnotationError):
        store.reject_annotation(rejected.id)


def test_clear_suggestions_only_touches_unverified_ai_suggestions(store):
    code = store.create_code("A")
    other = store.create_code("B")
    s1 = dict(is_ai_suggested=True, is_verified=False)
    store.add_annotation("d1", code.id, 0, 5, "x", **s1)
    keep_d2 = store.add_annotation("d2", code.id, 0, 5, "x", **s1)
    accepted = store.add_annotation("d1", code.id, 10, 15, "x", is_ai_suggested=True)
    manual = store.add_annotation("d1", code.id, 20, 25, "x")
    unverified_manual = store.add_annotation("d1", code.id, 30, 35, "x", is_verified=False)
    other_code = store.add_annotation("d1", other.id, 0, 5, "x", **s1)

    assert store.clear_suggestions(code.id, document_ids=["d1"]) == 1
    assert keep_d2 in store.list_annotations()
    assert store.clear_suggestions(code.id) == 1
    remaining = store.list_annotations()
    assert set(a.id for a in remaining) == {
        accepted.id,
        manual.id,
        unverified_manual.id,
        other_code.id,
    }


def test_counts(store):
    code = store.create_code("A")
    store.add_annotation("d1", code.id, 0, 5, "x")
    store.add_annotation("d1", code.id, 5, 9, "x")
    store.add_annotation("d1", code.id, 9, 12, "x", is_ai_suggested=True, is_verified=False)
    assert store.counts(code.id) == (2, 1)
    assert store.counts("unknown") == (0, 0)


def test_iter_sentences_order():
    store = SentenceStore()
    first = store.add_document(
        "a.txt",
        "One. Two.",
        [Sentence(0, "One.", 0, 4), Sentence(1, "Two.", 5, 9)],
        [[1.0, 0.0], [0.0, 1.0]],
    )
    second = store.add_document(
        "b.txt", "Three.", [Sentence(0, "Three.", 0, 6)], [[0.6, 0.8]]
    )
    items = list(store.iter_sentences())
    assert [(d.id, s.text, v) for d, s, v in items] == [
        (first.id, "One.", [1.0, 0.0]),
        (first.id, "Two.", [0.0, 1.0]),
        (second.id, "Three.", [0.6, 0.8]),
    ]

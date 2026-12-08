"""Undo and redo work for every action that changes saved data."""

from fastapi.testclient import TestClient

from app.coding import CodingStore
from app.db import Database
from app.history import History
from app.search import SentenceStore


def snapshot(client: TestClient) -> dict:
    """Everything a person can see, to compare before and after."""
    return {
        "documents": client.get("/api/documents").json(),
        "codes": client.get("/api/codes").json(),
        "annotations": client.get("/api/annotations").json(),
    }


def undo(client: TestClient) -> dict:
    response = client.post("/api/undo")
    assert response.status_code == 200, response.text
    return response.json()


def redo(client: TestClient) -> dict:
    response = client.post("/api/redo")
    assert response.status_code == 200, response.text
    return response.json()


def check_round_trip(client: TestClient, before: dict, label: str) -> None:
    """The last action can be undone back to `before` and redone again."""
    after = snapshot(client)
    assert after != before
    assert client.get("/api/history").json()["undo_label"] == label
    assert undo(client)["done"] == label
    assert snapshot(client) == before
    assert redo(client)["done"] == label
    assert snapshot(client) == after


def test_nothing_to_undo_or_redo(client):
    assert client.get("/api/history").json() == {
        "can_undo": False,
        "can_redo": False,
        "undo_label": None,
        "redo_label": None,
    }
    assert client.post("/api/undo").status_code == 409
    assert client.post("/api/redo").status_code == 409


def test_upload_and_delete_document(client, upload):
    before = snapshot(client)
    doc = upload("a.txt", "The wifi is slow. Rent is high.")
    check_round_trip(client, before, "upload document")

    code = client.post("/api/codes", json={"name": "Internet"}).json()
    client.post(
        "/api/annotations",
        json={"document_id": doc["id"], "code_id": code["id"], "start_char": 0, "end_char": 17},
    )
    before = snapshot(client)
    assert client.delete(f"/api/documents/{doc['id']}").status_code == 204
    assert client.get("/api/annotations").json() == []
    check_round_trip(client, before, "delete document")

    # After undoing the delete, the document can be searched again.
    undo(client)
    hits = client.post("/api/search", json={"query": "wifi"}).json()["results"]
    assert hits and hits[0]["document_id"] == doc["id"]


def test_code_actions(client):
    before = snapshot(client)
    parent = client.post("/api/codes", json={"name": "Access"}).json()
    check_round_trip(client, before, "create code")

    before = snapshot(client)
    client.patch(f"/api/codes/{parent['id']}", json={"name": "Getting online"})
    check_round_trip(client, before, "edit code")

    client.post("/api/codes", json={"name": "Cost", "parent_id": parent["id"]})
    before = snapshot(client)
    client.delete(f"/api/codes/{parent['id']}")
    assert client.get("/api/codes").json() == []
    check_round_trip(client, before, "delete code")


def test_annotation_actions(client, upload):
    doc = upload("a.txt", "The wifi is slow. Rent is high. Buses are late.")
    code = client.post("/api/codes", json={"name": "Internet", "description": "wifi"}).json()

    before = snapshot(client)
    manual = client.post(
        "/api/annotations",
        json={"document_id": doc["id"], "code_id": code["id"], "start_char": 18, "end_char": 31},
    ).json()
    check_round_trip(client, before, "code passage")

    before = snapshot(client)
    client.delete(f"/api/annotations/{manual['id']}")
    check_round_trip(client, before, "remove passage")

    before = snapshot(client)
    client.post("/api/autocode/deductive", json={"threshold": 0.1})
    suggestions = client.get("/api/annotations", params={"status": "suggested"}).json()
    assert suggestions
    check_round_trip(client, before, "suggest from codebook")

    first = suggestions[0]["id"]
    before = snapshot(client)
    client.patch(f"/api/annotations/{first}", json={"is_verified": True})
    check_round_trip(client, before, "accept passage")

    undo(client)
    before = snapshot(client)
    client.post(f"/api/annotations/{first}/reject")
    check_round_trip(client, before, "reject suggestion")

    # Undoing a reject also forgets that the span was rejected.
    undo(client)
    client.patch(f"/api/annotations/{first}", json={"is_verified": True})
    before = snapshot(client)
    client.post("/api/annotations/bulk", json={"ids": [first], "action": "reject"})
    check_round_trip(client, before, "review suggestions")


def test_accept_theme(client, upload):
    doc = upload("a.txt", "The wifi is slow. The wifi drops.")
    before = snapshot(client)
    response = client.post(
        "/api/autocode/themes/accept",
        json={
            "name": "Wifi",
            "members": [
                {"document_id": doc["id"], "start_char": 0, "end_char": 17, "similarity": 0.9}
            ],
        },
    )
    assert response.status_code == 201, response.text
    check_round_trip(client, before, "accept theme")


def test_several_steps_undo_in_order_and_new_action_clears_redo(client):
    for name in ("A", "B", "C"):
        client.post("/api/codes", json={"name": name})
    undo(client)
    undo(client)
    assert [c["name"] for c in client.get("/api/codes").json()] == ["A"]
    redo(client)
    assert [c["name"] for c in client.get("/api/codes").json()] == ["A", "B"]

    client.post("/api/codes", json={"name": "D"})
    assert client.get("/api/history").json()["can_redo"] is False
    assert client.post("/api/redo").status_code == 409


def test_reads_and_failed_requests_are_not_recorded(client, upload):
    upload("a.txt", "The wifi is slow.")
    client.post("/api/search", json={"query": "wifi"})
    client.post("/api/codes", json={"name": ""})  # rejected, nothing saved
    assert client.get("/api/history").json()["undo_label"] == "upload document"


def test_history_keeps_only_the_newest_steps():
    db = Database()
    history = History(db, max_steps=2)
    coding = CodingStore(db)
    for name in ("A", "B", "C"):
        since = history.mark()
        coding.create_code(name)
        history.commit(since, f"create {name}")
    assert history.undo() == "create C"
    assert history.undo() == "create B"
    assert history.undo() is None
    coding.reload()
    assert [c.name for c in coding.list_codes()] == ["A"]


def test_undo_restores_exact_vectors():
    db = Database()
    store = SentenceStore(db)
    from app.parser import Sentence

    since = db.history.mark()
    doc = store.add_document("a.txt", "Hi.", [Sentence(0, "Hi.", 0, 3)], [[0.1, 0.7]])
    db.history.commit(since, "upload document")
    since = db.history.mark()
    store.delete_document(doc.id)
    db.history.commit(since, "delete document")
    db.history.undo()
    store.reload()
    assert [v for _, _, v in store.iter_sentences()] == [[0.1, 0.7]]

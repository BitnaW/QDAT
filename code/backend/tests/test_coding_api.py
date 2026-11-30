"""Endpoint tests for the codebook and annotation API."""

from app.coding import PALETTE
from app.main import app

TEXT = "Our internet connection is slow. The roads are bad in winter. We trust our neighbors."


def _code(client, name, **extra):
    response = client.post("/api/codes", json={"name": name, **extra})
    assert response.status_code == 201, response.text
    return response.json()


def _suggest(document_id, code_id, start, end, text):
    """Add an AI suggestion directly to the store (autocoding is a later issue)."""
    annotation = app.state.coding_store.add_annotation(
        document_id,
        code_id,
        start,
        end,
        text,
        confidence_score=0.8,
        is_ai_suggested=True,
        is_verified=False,
    )
    return annotation.id


# Codes


def test_create_and_list_codes(client):
    access = _code(client, " Access ", description="Getting online")
    assert access["name"] == "Access"
    assert access["color"] == PALETTE[0]
    assert access["is_ai_generated"] is False
    assert access["reference_count"] == 0 and access["suggestion_count"] == 0
    cost = _code(client, "Cost", color="#AbCdEf")
    assert cost["color"] == "#AbCdEf"
    names = [c["name"] for c in client.get("/api/codes").json()]
    assert names == ["Access", "Cost"]


def test_create_code_errors(client):
    _code(client, "Access")
    assert client.post("/api/codes", json={"name": "ACCESS"}).status_code == 409
    assert client.post("/api/codes", json={"name": "x", "parent_id": "nope"}).status_code == 404
    assert client.post("/api/codes", json={"name": "   "}).status_code == 422
    assert client.post("/api/codes", json={"name": ""}).status_code == 422
    assert client.post("/api/codes", json={"name": "a" * 121}).status_code == 422
    assert client.post("/api/codes", json={"name": "x", "color": "red"}).status_code == 422


def test_update_code(client):
    parent = _code(client, "Parent")
    code = _code(client, "Child", description="old", parent_id=parent["id"])

    response = client.patch(f"/api/codes/{code['id']}", json={"name": "Renamed"})
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Renamed"
    assert body["description"] == "old"  # omitted fields are unchanged
    assert body["parent_id"] == parent["id"]

    body = client.patch(
        f"/api/codes/{code['id']}", json={"description": None, "parent_id": None}
    ).json()
    assert body["description"] is None
    assert body["parent_id"] is None


def test_update_code_errors(client):
    root = _code(client, "Root")
    child = _code(client, "Child", parent_id=root["id"])
    _code(client, "Other")
    assert client.patch("/api/codes/missing", json={"name": "x"}).status_code == 404
    assert client.patch(f"/api/codes/{root['id']}", json={"name": "other"}).status_code == 409
    assert (
        client.patch(f"/api/codes/{root['id']}", json={"parent_id": child["id"]}).status_code
        == 400
    )
    assert (
        client.patch(f"/api/codes/{root['id']}", json={"parent_id": "missing"}).status_code
        == 404
    )
    assert client.patch(f"/api/codes/{root['id']}", json={"name": " "}).status_code == 422


def test_delete_code_cascades_to_children_and_annotations(client, upload):
    doc = upload("a.txt", TEXT)
    root = _code(client, "Root")
    child = _code(client, "Child", parent_id=root["id"])
    other = _code(client, "Other")
    for code in (root, child, other):
        client.post(
            "/api/annotations",
            json={"document_id": doc["id"], "code_id": code["id"], "start_char": 0, "end_char": 3},
        )

    assert client.delete(f"/api/codes/{root['id']}").status_code == 204
    assert [c["id"] for c in client.get("/api/codes").json()] == [other["id"]]
    annotations = client.get("/api/annotations").json()
    assert [a["code_id"] for a in annotations] == [other["id"]]
    assert client.delete(f"/api/codes/{root['id']}").status_code == 404


# Annotations


def test_manual_annotation(client, upload):
    doc = upload("a.txt", TEXT)
    code = _code(client, "Access")
    response = client.post(
        "/api/annotations",
        json={
            "document_id": doc["id"],
            "code_id": code["id"],
            "start_char": 4,
            "end_char": 12,
            "notes": "slow",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["selected_text"] == TEXT[4:12] == "internet"
    assert body["is_ai_suggested"] is False
    assert body["is_verified"] is True
    assert body["confidence_score"] == 1.0
    assert body["status"] == "accepted"
    assert body["code_name"] == "Access"
    assert body["code_color"] == code["color"]
    assert body["filename"] == "a.txt"
    assert body["notes"] == "slow"


def test_manual_annotation_errors(client, upload):
    doc = upload("a.txt", TEXT)
    code = _code(client, "Access")

    def post(**overrides):
        payload = {"document_id": doc["id"], "code_id": code["id"], "start_char": 0, "end_char": 5}
        payload.update(overrides)
        return client.post("/api/annotations", json=payload).status_code

    assert post(document_id="missing") == 404
    assert post(code_id="missing") == 404
    assert post(start_char=-1) == 422
    assert post(start_char=5, end_char=5) == 422
    assert post(start_char=6, end_char=5) == 422
    assert post(end_char=len(TEXT) + 1) == 422
    assert post(start_char=0, end_char=len(TEXT)) == 201


def test_list_annotations_filters_and_status(client, upload):
    doc1 = upload("a.txt", TEXT)
    doc2 = upload("b.txt", TEXT)
    access = _code(client, "Access")
    roads = _code(client, "Roads")
    manual = client.post(
        "/api/annotations",
        json={"document_id": doc1["id"], "code_id": access["id"], "start_char": 33, "end_char": 61},
    ).json()
    suggestion = _suggest(doc1["id"], roads["id"], 0, 32, TEXT[0:32])
    other_doc = _suggest(doc2["id"], access["id"], 0, 32, TEXT[0:32])

    all_ids = [a["id"] for a in client.get("/api/annotations").json()]
    assert all_ids == [suggestion, manual["id"], other_doc]  # by document, then start_char

    def ids(**params):
        return [a["id"] for a in client.get("/api/annotations", params=params).json()]

    assert ids(document_id=doc1["id"]) == [suggestion, manual["id"]]
    assert ids(code_id=access["id"]) == [manual["id"], other_doc]
    assert ids(status="suggested") == [suggestion, other_doc]
    assert ids(status="accepted") == [manual["id"]]
    assert ids(document_id=doc2["id"], status="suggested") == [other_doc]
    assert client.get("/api/annotations", params={"status": "maybe"}).status_code == 422

    listed = client.get("/api/annotations", params={"status": "suggested"}).json()[0]
    assert listed["status"] == "suggested"
    assert listed["confidence_score"] == 0.8


def test_code_counts(client, upload):
    doc = upload("a.txt", TEXT)
    code = _code(client, "Access")
    client.post(
        "/api/annotations",
        json={"document_id": doc["id"], "code_id": code["id"], "start_char": 0, "end_char": 3},
    )
    _suggest(doc["id"], code["id"], 4, 12, "internet")
    _suggest(doc["id"], code["id"], 13, 23, "connection")
    listed = client.get("/api/codes").json()[0]
    assert listed["reference_count"] == 1
    assert listed["suggestion_count"] == 2


def test_accept_and_update_notes(client, upload):
    doc = upload("a.txt", TEXT)
    code = _code(client, "Access")
    ann_id = _suggest(doc["id"], code["id"], 4, 12, "internet")

    body = client.patch(f"/api/annotations/{ann_id}", json={"is_verified": True}).json()
    assert body["status"] == "accepted" and body["is_verified"] is True

    body = client.patch(f"/api/annotations/{ann_id}", json={"notes": "good"}).json()
    assert body["notes"] == "good" and body["is_verified"] is True
    body = client.patch(f"/api/annotations/{ann_id}", json={"notes": None}).json()
    assert body["notes"] is None

    assert client.patch("/api/annotations/missing", json={"is_verified": True}).status_code == 404


def test_delete_annotation_does_not_record_rejection(client, upload):
    doc = upload("a.txt", TEXT)
    code = _code(client, "Access")
    ann_id = _suggest(doc["id"], code["id"], 4, 12, "internet")
    assert client.delete(f"/api/annotations/{ann_id}").status_code == 204
    assert client.get("/api/annotations").json() == []
    assert not app.state.coding_store.is_rejected(code["id"], doc["id"], 4, 12)
    assert client.delete(f"/api/annotations/{ann_id}").status_code == 404


def test_reject_annotation(client, upload):
    doc = upload("a.txt", TEXT)
    code = _code(client, "Access")
    ann_id = _suggest(doc["id"], code["id"], 4, 12, "internet")
    assert client.post(f"/api/annotations/{ann_id}/reject").status_code == 204
    assert client.get("/api/annotations").json() == []
    assert app.state.coding_store.is_rejected(code["id"], doc["id"], 4, 12)
    assert client.post(f"/api/annotations/{ann_id}/reject").status_code == 404

    manual = client.post(
        "/api/annotations",
        json={"document_id": doc["id"], "code_id": code["id"], "start_char": 0, "end_char": 3},
    ).json()
    response = client.post(f"/api/annotations/{manual['id']}/reject")
    assert response.status_code == 400
    assert "use DELETE" in response.json()["detail"]


def test_bulk_accept_and_reject_with_missing_id(client, upload):
    doc = upload("a.txt", TEXT)
    code = _code(client, "Access")
    a = _suggest(doc["id"], code["id"], 0, 3, "Our")
    b = _suggest(doc["id"], code["id"], 4, 12, "internet")
    c = _suggest(doc["id"], code["id"], 13, 23, "connection")

    response = client.post(
        "/api/annotations/bulk", json={"ids": [a, "missing", b], "action": "accept"}
    )
    assert response.status_code == 200
    assert response.json() == {"updated": 2, "missing": ["missing"]}
    assert [x["id"] for x in client.get("/api/annotations", params={"status": "accepted"}).json()] == [a, b]

    response = client.post("/api/annotations/bulk", json={"ids": [c], "action": "reject"})
    assert response.json() == {"updated": 1, "missing": []}
    assert app.state.coding_store.is_rejected(code["id"], doc["id"], 13, 23)
    assert client.get("/api/annotations", params={"status": "suggested"}).json() == []


def test_bulk_validation(client):
    assert client.post("/api/annotations/bulk", json={"ids": [], "action": "accept"}).status_code == 422
    assert client.post("/api/annotations/bulk", json={"ids": ["x"], "action": "maybe"}).status_code == 422

"""Merging, splitting and reassigning codes, and deleting a code but keeping its passages."""

from app.coding import CodingStore
from app.db import Database
from tests.test_history import check_round_trip, snapshot


def code(client, name, **extra):
    response = client.post("/api/codes", json={"name": name, **extra})
    assert response.status_code == 201, response.text
    return response.json()


def annotate(client, doc, code_id, start, end):
    response = client.post(
        "/api/annotations",
        json={"document_id": doc["id"], "code_id": code_id, "start_char": start, "end_char": end},
    )
    assert response.status_code == 201, response.text
    return response.json()


def names(client):
    return sorted(c["name"] for c in client.get("/api/codes").json())


def passages(client, code_id):
    return sorted(
        (a["start_char"], a["status"])
        for a in client.get("/api/annotations", params={"code_id": code_id}).json()
    )


TEXT = "The wifi is slow. Rent is high. Buses are late. Fees keep rising."


def test_merge_moves_passages_children_and_removes_sources(client, upload):
    doc = upload("a.txt", TEXT)
    target = code(client, "Internet")
    source = code(client, "Wifi")
    child = code(client, "Speed", parent_id=source["id"])
    annotate(client, doc, target["id"], 0, 17)
    annotate(client, doc, source["id"], 0, 17)  # same span as the target: kept once
    annotate(client, doc, source["id"], 18, 31)
    annotate(client, doc, child["id"], 32, 47)

    before = snapshot(client)
    response = client.post(f"/api/codes/{target['id']}/merge", json={"source_ids": [source["id"]]})
    assert response.status_code == 200, response.text
    assert response.json()["reference_count"] == 2
    assert names(client) == ["Internet", "Speed"]
    assert passages(client, target["id"]) == [(0, "accepted"), (18, "accepted")]
    moved_child = next(c for c in client.get("/api/codes").json() if c["name"] == "Speed")
    assert moved_child["parent_id"] == target["id"]
    check_round_trip(client, before, "merge codes")


def test_merge_keeps_accepted_when_one_copy_was_a_suggestion():
    coding = CodingStore(Database())
    target = coding.create_code("A")
    source = coding.create_code("B")
    coding.add_annotation("d", target.id, 0, 4, "wifi", is_ai_suggested=True, is_verified=False)
    coding.add_annotation("d", source.id, 0, 4, "wifi")
    rejected = coding.add_annotation("d", source.id, 5, 9, "slow", is_ai_suggested=True, is_verified=False)
    coding.reject_annotation(rejected.id)
    coding.merge_codes(target.id, [source.id])
    [only] = coding.list_annotations()
    assert only.code_id == target.id and only.is_verified
    assert coding.is_rejected(target.id, "d", 5, 9)


def test_merge_errors(client):
    parent = code(client, "Parent")
    child = code(client, "Child", parent_id=parent["id"])
    url = f"/api/codes/{child['id']}/merge"
    assert client.post(url, json={"source_ids": [parent["id"]]}).status_code == 400
    assert client.post(url, json={"source_ids": [child["id"]]}).status_code == 400
    assert client.post(url, json={"source_ids": ["nope"]}).status_code == 404
    assert client.post(url, json={"source_ids": []}).status_code == 422

    # A moved child code may not clash with a child code of the target.
    other = code(client, "Other")
    code(client, "Child", parent_id=other["id"])
    clash = client.post(f"/api/codes/{parent['id']}/merge", json={"source_ids": [other["id"]]})
    assert clash.status_code == 409
    assert names(client) == ["Child", "Child", "Other", "Parent"]


def test_split_moves_chosen_passages_to_a_new_sibling(client, upload):
    doc = upload("a.txt", TEXT)
    parent = code(client, "Problems")
    broad = code(client, "Costs", parent_id=parent["id"])
    rent = annotate(client, doc, broad["id"], 18, 31)
    annotate(client, doc, broad["id"], 48, 65)

    before = snapshot(client)
    response = client.post(
        f"/api/codes/{broad['id']}/split",
        json={"name": "Housing", "annotation_ids": [rent["id"]]},
    )
    assert response.status_code == 201, response.text
    new = response.json()
    assert new["parent_id"] == parent["id"] and new["reference_count"] == 1
    assert passages(client, broad["id"]) == [(48, "accepted")]
    assert passages(client, new["id"]) == [(18, "accepted")]
    check_round_trip(client, before, "split code")


def test_split_errors(client, upload):
    doc = upload("a.txt", TEXT)
    first = code(client, "First")
    second = code(client, "Second")
    mine = annotate(client, doc, first["id"], 0, 17)
    theirs = annotate(client, doc, second["id"], 18, 31)
    url = f"/api/codes/{first['id']}/split"
    assert client.post(url, json={"name": "New", "annotation_ids": [theirs["id"]]}).status_code == 400
    assert client.post(url, json={"name": "New", "annotation_ids": ["nope"]}).status_code == 404
    assert client.post(url, json={"name": "Second", "annotation_ids": [mine["id"]]}).status_code == 409
    assert names(client) == ["First", "Second"]


def test_reassign_passages(client, upload):
    doc = upload("a.txt", TEXT)
    first = code(client, "First")
    second = code(client, "Second")
    a = annotate(client, doc, first["id"], 0, 17)
    annotate(client, doc, first["id"], 18, 31)

    before = snapshot(client)
    response = client.post(
        "/api/annotations/reassign", json={"ids": [a["id"], "nope"], "code_id": second["id"]}
    )
    assert response.json() == {"updated": 1, "missing": ["nope"]}
    assert passages(client, first["id"]) == [(18, "accepted")]
    assert passages(client, second["id"]) == [(0, "accepted")]
    check_round_trip(client, before, "move passages")

    bad = client.post("/api/annotations/reassign", json={"ids": [a["id"]], "code_id": "nope"})
    assert bad.status_code == 404


def test_delete_code_can_move_its_passages(client, upload):
    doc = upload("a.txt", TEXT)
    keep = code(client, "Keep")
    old = code(client, "Old")
    child = code(client, "Old child", parent_id=old["id"])
    annotate(client, doc, old["id"], 0, 17)
    annotate(client, doc, child["id"], 18, 31)

    assert client.delete(f"/api/codes/{old['id']}", params={"move_to": child["id"]}).status_code == 400
    assert client.delete(f"/api/codes/{old['id']}", params={"move_to": "nope"}).status_code == 404

    before = snapshot(client)
    response = client.delete(f"/api/codes/{old['id']}", params={"move_to": keep["id"]})
    assert response.status_code == 204
    assert names(client) == ["Keep"]
    assert passages(client, keep["id"]) == [(0, "accepted"), (18, "accepted")]
    check_round_trip(client, before, "delete code")

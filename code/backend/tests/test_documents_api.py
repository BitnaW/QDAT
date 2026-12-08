"""Deleting documents, document summaries and the search similarity range."""


def test_delete_document_removes_its_passages(client, upload):
    keep = upload("keep.txt", "Rent is high.")
    doc = upload("a.txt", "The wifi is slow. Rent is high.")
    code = client.post("/api/codes", json={"name": "Internet"}).json()
    for document in (keep, doc):
        client.post(
            "/api/annotations",
            json={"document_id": document["id"], "code_id": code["id"], "start_char": 0, "end_char": 4},
        )

    assert client.delete(f"/api/documents/{doc['id']}").status_code == 204
    assert [d["id"] for d in client.get("/api/documents").json()] == [keep["id"]]
    assert client.get(f"/api/documents/{doc['id']}").status_code == 404
    assert [a["document_id"] for a in client.get("/api/annotations").json()] == [keep["id"]]
    assert client.get("/api/codes").json()[0]["reference_count"] == 1
    hits = client.post("/api/search", json={"query": "wifi"}).json()["results"]
    assert all(hit["document_id"] != doc["id"] for hit in hits)


def test_delete_unknown_document(client):
    assert client.delete("/api/documents/nope").status_code == 404


def test_summary_picks_representative_sentences_in_order(client, upload):
    doc = upload(
        "a.txt",
        "The wifi is slow. The wifi keeps dropping. I like cats. Wifi costs too much.",
    )
    response = client.get(f"/api/documents/{doc['id']}/summary", params={"sentences": 2})
    assert response.status_code == 200
    body = response.json()
    texts = [s["text"] for s in body["sentences"]]
    assert len(texts) == 2
    assert "I like cats." not in texts
    indexes = [s["index"] for s in body["sentences"]]
    assert indexes == sorted(indexes)


def test_summary_of_unknown_document(client):
    assert client.get("/api/documents/nope/summary").status_code == 404


def test_search_similarity_range(client, upload):
    upload("a.txt", "The wifi is slow. Rent is high.")
    everything = client.post("/api/search", json={"query": "wifi", "threshold": -1}).json()["results"]
    top = everything[0]["similarity"]
    capped = client.post(
        "/api/search", json={"query": "wifi", "threshold": -1, "max_threshold": top - 0.01}
    ).json()["results"]
    assert len(capped) == len(everything) - 1
    assert all(hit["similarity"] <= top - 0.01 for hit in capped)

    bad = client.post("/api/search", json={"query": "wifi", "threshold": 0.5, "max_threshold": 0.2})
    assert bad.status_code == 400


# Coding counts

def _annotate(client, doc, code, start, end):
    client.post(
        "/api/annotations",
        json={"document_id": doc["id"], "code_id": code["id"], "start_char": start, "end_char": end},
    )


def test_document_coding_counts(client, upload):
    from app.main import app

    doc1 = upload("a.txt", "The wifi is slow. Rent is high. Roads are bad.")
    doc2 = upload("b.txt", "Nothing coded here.")
    a = client.post("/api/codes", json={"name": "A"}).json()
    b = client.post("/api/codes", json={"name": "B"}).json()
    _annotate(client, doc1, a, 0, 5)
    _annotate(client, doc1, a, 10, 15)
    _annotate(client, doc1, b, 20, 25)
    app.state.coding_store.add_annotation(
        doc1["id"], b["id"], 30, 35, "x", confidence_score=0.8,
        is_ai_suggested=True, is_verified=False,
    )

    listed = {d["id"]: d for d in client.get("/api/documents").json()}
    assert (listed[doc1["id"]]["code_count"], listed[doc1["id"]]["passage_count"],
            listed[doc1["id"]]["suggestion_count"]) == (2, 3, 1)
    assert all(listed[doc2["id"]][k] == 0 for k in
               ("code_count", "passage_count", "suggestion_count", "coverage", "note_count"))
    assert client.get(f"/api/documents/{doc1['id']}").json()["passage_count"] == 3

    client.delete(f"/api/codes/{a['id']}")
    after = client.get(f"/api/documents/{doc1['id']}").json()
    assert (after["code_count"], after["passage_count"]) == (1, 1)


def test_document_coverage_counts_overlaps_once(client, upload):
    doc = upload("a.txt", "x" * 40)
    code = client.post("/api/codes", json={"name": "A"}).json()
    _annotate(client, doc, code, 0, 10)
    _annotate(client, doc, code, 5, 20)
    assert client.get(f"/api/documents/{doc['id']}").json()["coverage"] == 0.5


def test_document_note_count(client, upload):
    doc = upload("a.txt", "Some text.")
    client.post("/api/notes", json={"target_type": "document", "target_id": doc["id"], "title": "t"})
    assert client.get("/api/documents").json()[0]["note_count"] == 1
    assert client.get(f"/api/documents/{doc['id']}").json()["note_count"] == 1


def test_covered_characters():
    from app.coding.store import covered_characters

    assert covered_characters([]) == 0
    assert covered_characters([(0, 10), (2, 5)]) == 10  # nested
    assert covered_characters([(0, 5), (5, 8)]) == 8  # touching
    assert covered_characters([(0, 3), (10, 12)]) == 5  # disjoint

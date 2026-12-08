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

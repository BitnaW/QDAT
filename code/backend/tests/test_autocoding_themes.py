"""Tests for theme discovery: POST /api/autocode/themes and /themes/accept."""

from app.autocoding import inductive

INTERNET = [
    "The internet connection keeps dropping.",
    "Our internet connection is very slow.",
    "Fiber internet would really change things.",
    "Getting online needs a better connection.",
]
COST = [
    "We cannot afford the monthly bill.",
    "The price of service is expensive.",
    "Money is tight so cost matters.",
    "Every bill seems more expensive now.",
]
ROADS = [
    "The roads are bad in winter.",
    "Snow makes the commute very long.",
    "We drive slowly on icy roads.",
    "Winter roads close the school often.",
]
SHORT = ["Yes.", "Okay."]
TEXT = " ".join(INTERNET + COST + SHORT + ROADS)


def themes(client, **body):
    response = client.post("/api/autocode/themes", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def member_texts(theme):
    return {m["text"] for m in theme["members"]}


def test_groups_sentences_into_themes(client, upload):
    doc = upload("a.txt", TEXT)
    result = themes(client)

    assert result["sentence_count"] == 12  # the two short sentences are skipped
    assert result["unclustered_count"] == 0
    assert [t["id"] for t in result["themes"]] == ["theme-1", "theme-2", "theme-3"]
    internet, cost, roads = result["themes"]  # equal sizes: first sentence decides
    assert member_texts(internet) == set(INTERNET)
    assert member_texts(cost) == set(COST)
    assert member_texts(roads) == set(ROADS)

    assert set(internet["keywords"][:2]) == {"connection", "internet"}
    assert "roads" in roads["keywords"]
    assert {"bill", "expensive"} & set(cost["keywords"])
    for theme in result["themes"]:
        assert theme["size"] == 4
        assert 1 <= len(theme["keywords"]) <= 3
        assert theme["label"] == " / ".join(theme["keywords"])
        assert theme["exemplars"] == theme["members"][:3]
        sims = [m["similarity"] for m in theme["members"]]
        assert sims == sorted(sims, reverse=True)
        for m in theme["members"]:
            assert m["filename"] == "a.txt"
            assert m["document_id"] == doc["id"]
            assert TEXT[m["start_char"] : m["end_char"]] == m["text"]


def test_keywords_come_from_own_sentences(client, upload):
    upload("a.txt", TEXT)
    for theme in themes(client)["themes"]:
        words = " ".join(member_texts(theme)).lower()
        assert all(k in words for k in theme["keywords"])


def test_min_words(client, upload):
    upload("a.txt", TEXT)
    result = themes(client, min_words=1)
    assert result["sentence_count"] == 14
    # "Yes." and "Okay." form a pair, smaller than min_cluster_size.
    assert result["unclustered_count"] == 2
    assert len(result["themes"]) == 3


def test_n_clusters(client, upload):
    upload("a.txt", TEXT)
    result = themes(client, n_clusters=2)
    assert sorted(t["size"] for t in result["themes"]) == [4, 8]
    assert result["themes"][0]["size"] == 8


def test_min_cluster_size_drops_small_groups(client, upload):
    upload("a.txt", TEXT + " We trust our neighbors here. The community helps each other.")
    result = themes(client)
    assert result["sentence_count"] == 14
    assert result["unclustered_count"] == 2
    assert len(result["themes"]) == 3

    result = themes(client, min_cluster_size=2)
    assert result["unclustered_count"] == 0
    assert len(result["themes"]) == 4


def test_max_themes(client, upload):
    upload("a.txt", TEXT)
    result = themes(client, max_themes=1)
    assert [t["id"] for t in result["themes"]] == ["theme-1"]
    assert member_texts(result["themes"][0]) == set(INTERNET)


def test_deterministic(client, upload):
    upload("a.txt", TEXT)
    upload("b.txt", " ".join(reversed(INTERNET + COST + ROADS)))
    assert themes(client) == themes(client)
    assert themes(client, n_clusters=4) == themes(client, n_clusters=4)


def test_exclude_coded(client, upload):
    doc = upload("a.txt", TEXT)
    code = client.post("/api/codes", json={"name": "Access"}).json()
    start = TEXT.index(INTERNET[0])
    client.post(
        "/api/annotations",
        json={"document_id": doc["id"], "code_id": code["id"], "start_char": start, "end_char": start + 5},
    )

    result = themes(client)
    assert result["sentence_count"] == 11
    clustered = set().union(*(member_texts(t) for t in result["themes"]))
    assert INTERNET[0] not in clustered

    assert themes(client, exclude_coded=False)["sentence_count"] == 12


def test_document_ids(client, upload):
    upload("a.txt", " ".join(INTERNET))
    doc2 = upload("b.txt", " ".join(ROADS))
    result = themes(client, document_ids=[doc2["id"]])
    assert result["sentence_count"] == 4
    assert [member_texts(t) for t in result["themes"]] == [set(ROADS)]


def test_errors(client, upload, monkeypatch):
    response = client.post("/api/autocode/themes", json={})
    assert response.status_code == 400
    assert response.json()["detail"] == "Upload documents first"

    upload("a.txt", TEXT)
    response = client.post("/api/autocode/themes", json={"document_ids": ["nope"]})
    assert response.status_code == 404
    assert "nope" in response.json()["detail"]

    assert client.post("/api/autocode/themes", json={"n_clusters": 13}).status_code == 422
    assert client.post("/api/autocode/themes", json={"n_clusters": 1}).status_code == 422
    assert client.post("/api/autocode/themes", json={"similarity_threshold": 1}).status_code == 422

    monkeypatch.setattr(inductive, "MAX_CLUSTER_SENTENCES", 5)
    response = client.post("/api/autocode/themes", json={})
    assert response.status_code == 422
    assert response.json()["detail"] == "Too many sentences to cluster (12). Select fewer documents."


def test_too_few_sentences_gives_no_themes(client, upload):
    upload("a.txt", "Only one sentence here today.")
    assert themes(client) == {"sentence_count": 1, "unclustered_count": 1, "themes": []}


# Accepting a theme


def test_accept_theme(client, upload):
    upload("a.txt", TEXT)
    theme = themes(client)["themes"][0]
    members = [
        {k: m[k] for k in ("document_id", "start_char", "end_char", "similarity")}
        for m in theme["members"]
    ]
    response = client.post(
        "/api/autocode/themes/accept",
        json={"name": "Connectivity", "description": "From a theme", "members": members},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["suggestions_created"] == 4
    code = body["code"]
    assert code["name"] == "Connectivity"
    assert code["is_ai_generated"] is True
    assert code["reference_count"] == 0 and code["suggestion_count"] == 4

    annotations = client.get("/api/annotations", params={"code_id": code["id"]}).json()
    assert {a["selected_text"] for a in annotations} == set(INTERNET)
    for a in annotations:
        assert a["status"] == "suggested" and a["is_ai_suggested"] is True
    by_text = {m["text"]: m["similarity"] for m in theme["members"]}
    for a in annotations:
        assert a["confidence_score"] == min(1.0, by_text[a["selected_text"]])


def test_accept_with_bad_member_creates_nothing(client, upload):
    doc = upload("a.txt", TEXT)
    good = {"document_id": doc["id"], "start_char": 0, "end_char": 10, "similarity": 0.9}

    bad_doc = {**good, "document_id": "nope"}
    response = client.post(
        "/api/autocode/themes/accept", json={"name": "A", "members": [good, bad_doc]}
    )
    assert response.status_code == 404

    bad_offsets = {**good, "end_char": len(TEXT) + 1}
    response = client.post(
        "/api/autocode/themes/accept", json={"name": "A", "members": [good, bad_offsets]}
    )
    assert response.status_code == 422

    assert client.post("/api/autocode/themes/accept", json={"name": "A", "members": []}).status_code == 422
    assert client.post("/api/autocode/themes/accept", json={"name": " ", "members": [good]}).status_code == 422
    assert client.get("/api/codes").json() == []
    assert client.get("/api/annotations").json() == []


def test_accept_duplicate_name(client, upload):
    doc = upload("a.txt", TEXT)
    client.post("/api/codes", json={"name": "Connectivity"})
    member = {"document_id": doc["id"], "start_char": 0, "end_char": 10, "similarity": 0.9}
    response = client.post(
        "/api/autocode/themes/accept", json={"name": "connectivity", "members": [member]}
    )
    assert response.status_code == 409
    assert len(client.get("/api/codes").json()) == 1
    assert client.get("/api/annotations").json() == []

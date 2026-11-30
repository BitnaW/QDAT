"""Tests for deductive autocoding: the algorithm and POST /api/autocode/deductive."""

import numpy as np
import pytest

from app.autocoding.deductive import build_prototype, definition_text
from app.coding.store import Code
from app.embedding import EmbeddingService
from app.main import app
from tests.fakes import KeywordEmbeddingModel

INTERNET = [
    "The internet is slow.",
    "Our broadband connection drops often.",
    "We cannot get online at home.",
]
COST = [
    "Phone plans cost too much.",
    "We cannot afford the monthly bill.",
    "The price keeps rising.",
]
ROADS = [
    "The roads are icy in winter.",
    "Snow makes the commute long.",
    "We drive slowly.",
]
TEXT = " ".join(INTERNET + COST + ROADS)


class CountingModel(KeywordEmbeddingModel):
    """Keyword fake that records every text it is asked to embed."""

    def __init__(self) -> None:
        self.text_units: list[str] = []
        self.queries: list[str] = []

    def encode_text_units(self, texts):
        self.text_units.extend(texts)
        return super().encode_text_units(texts)

    def encode_query(self, text):
        self.queries.append(text)
        return super().encode_query(text)


@pytest.fixture
def codes(client):
    """Create the two test codes and return {short name: code json}."""
    internet = client.post(
        "/api/codes",
        json={"name": "Internet access", "description": "slow broadband internet connection"},
    ).json()
    cost = client.post(
        "/api/codes", json={"name": "Cost barriers", "description": "cannot afford the price"}
    ).json()
    return {"internet": internet, "cost": cost}


def run(client, **body):
    response = client.post("/api/autocode/deductive", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def texts_for(result, code_id):
    entry = next(r for r in result["results"] if r["code_id"] == code_id)
    return [s["selected_text"] for s in entry["suggestions"]]


def suggested(client, **params):
    return client.get("/api/annotations", params={"status": "suggested", **params}).json()


# Pure functions


def test_definition_text():
    code = Code("1", "Access", "getting online", "#000000", None, False)
    assert definition_text(code) == "Access: getting online"
    code.description = "  "
    assert definition_text(code) == "Access"
    code.description = None
    assert definition_text(code) == "Access"


def test_build_prototype_normalizes():
    prototype = build_prototype([3.0, 4.0], [])
    assert np.allclose(prototype, [0.6, 0.8])
    assert np.isclose(np.linalg.norm(build_prototype([1.0, 0.0], [[0.2, 0.9], [0.5, 0.5]])), 1.0)


def test_build_prototype_examples_change_it():
    alone = build_prototype([1.0, 0.0], [])
    with_example = build_prototype([1.0, 0.0], [[0.0, 1.0]])
    assert np.allclose(alone, [1.0, 0.0])
    assert np.allclose(with_example, [2**-0.5, 2**-0.5])
    # Each example counts once, as much as the definition.
    two_examples = build_prototype([1.0, 0.0], [[0.0, 1.0], [0.0, 1.0]])
    assert two_examples[1] > with_example[1]


# Endpoint


def test_groups_sentences_by_code_best_first(client, upload, codes):
    upload("a.txt", TEXT)
    result = run(client, threshold=0.5)

    assert result["threshold"] == 0.5
    assert [r["code_name"] for r in result["results"]] == ["Internet access", "Cost barriers"]
    assert set(texts_for(result, codes["internet"]["id"])) == set(INTERNET)
    assert set(texts_for(result, codes["cost"]["id"])) == set(COST)
    for entry in result["results"]:
        assert entry["suggestion_count"] == 3
        scores = [s["confidence_score"] for s in entry["suggestions"]]
        assert scores == sorted(scores, reverse=True)
        for s in entry["suggestions"]:
            assert s["status"] == "suggested"
            assert s["is_ai_suggested"] is True
            assert s["code_id"] == entry["code_id"]
    # The sentence with two internet words scores highest.
    assert texts_for(result, codes["internet"]["id"])[0] == INTERNET[1]


def test_threshold_and_top_k(client, upload, codes):
    upload("a.txt", TEXT)
    everything = run(client, threshold=-1.0, top_k_per_code=None)
    assert all(r["suggestion_count"] == 9 for r in everything["results"])

    limited = run(client, threshold=-1.0, top_k_per_code=2)
    assert all(r["suggestion_count"] == 2 for r in limited["results"])

    strict = run(client, threshold=0.9995, top_k_per_code=None)
    assert texts_for(strict, codes["internet"]["id"]) == [INTERNET[1]]
    assert texts_for(strict, codes["cost"]["id"]) == [COST[1]]


def test_code_with_no_matches_still_listed(client, upload, codes):
    client.post("/api/codes", json={"name": "Weather"})
    upload("a.txt", TEXT)
    result = run(client, threshold=0.5)
    assert [r["code_name"] for r in result["results"]] == [
        "Internet access",
        "Cost barriers",
        "Weather",
    ]
    assert result["results"][2] == {
        "code_id": result["results"][2]["code_id"],
        "code_name": "Weather",
        "suggestion_count": 0,
        "suggestions": [],
    }


def test_rerun_replaces_unverified_suggestions(client, upload, codes):
    upload("a.txt", TEXT)
    run(client, threshold=0.5)
    run(client, threshold=0.5)
    assert len(suggested(client)) == 6

    run(client, threshold=0.9995)
    # Only the strongest sentence of each code passes.
    assert sorted(a["selected_text"] for a in suggested(client)) == sorted([INTERNET[1], COST[1]])


def test_accepted_and_manual_are_kept_and_not_resuggested(client, upload, codes):
    doc = upload("a.txt", TEXT)
    internet_id = codes["internet"]["id"]
    first = run(client, threshold=0.5, code_ids=[internet_id])
    accepted = first["results"][0]["suggestions"][0]
    client.patch(f"/api/annotations/{accepted['id']}", json={"is_verified": True})

    # A manual annotation that only partly overlaps another internet sentence.
    start = TEXT.index(INTERNET[0])
    manual = client.post(
        "/api/annotations",
        json={"document_id": doc["id"], "code_id": internet_id, "start_char": start + 4, "end_char": start + 12},
    ).json()

    second = run(client, threshold=0.5, code_ids=[internet_id])
    assert texts_for(second, internet_id) == [INTERNET[2]]

    accepted_ids = [a["id"] for a in client.get("/api/annotations", params={"status": "accepted"}).json()]
    assert set(accepted_ids) == {manual["id"], accepted["id"]}


def test_rejected_span_not_resuggested(client, upload, codes):
    upload("a.txt", TEXT)
    internet_id = codes["internet"]["id"]
    first = run(client, threshold=0.5, code_ids=[internet_id])
    rejected = first["results"][0]["suggestions"][0]
    assert client.post(f"/api/annotations/{rejected['id']}/reject").status_code == 204

    second = run(client, threshold=0.5, code_ids=[internet_id])
    texts = texts_for(second, internet_id)
    assert rejected["selected_text"] not in texts
    assert len(texts) == 2


def test_document_ids_filter(client, upload, codes):
    doc1 = upload("a.txt", TEXT)
    doc2 = upload("b.txt", TEXT)
    run(client, threshold=0.5)
    assert len(suggested(client, document_id=doc1["id"])) == 6

    result = run(client, threshold=0.9995, document_ids=[doc2["id"]])
    for entry in result["results"]:
        assert all(s["document_id"] == doc2["id"] for s in entry["suggestions"])
    # doc1's earlier suggestions are left alone; doc2's were replaced.
    assert len(suggested(client, document_id=doc1["id"])) == 6
    assert len(suggested(client, document_id=doc2["id"])) == 2


def test_code_ids_filter(client, upload, codes):
    upload("a.txt", TEXT)
    run(client, threshold=0.5)
    cost_id = codes["cost"]["id"]
    internet_id = codes["internet"]["id"]

    result = run(client, threshold=0.9995, code_ids=[cost_id])
    assert [r["code_id"] for r in result["results"]] == [cost_id]
    # Internet suggestions from the first run are untouched.
    assert len(suggested(client, code_id=internet_id)) == 3


def test_only_definitions_and_examples_are_embedded(client, upload, codes):
    upload("a.txt", TEXT)
    model = CountingModel()
    app.state.embedding_service = EmbeddingService(model)

    first = run(client, threshold=0.5)
    assert model.text_units == []  # no examples yet, sentences reuse stored vectors
    assert model.queries == [
        "Internet access: slow broadband internet connection",
        "Cost barriers: cannot afford the price",
    ]

    accepted = first["results"][0]["suggestions"][0]
    client.patch(f"/api/annotations/{accepted['id']}", json={"is_verified": True})
    run(client, threshold=0.5)
    assert model.text_units == [accepted["selected_text"]]


def test_errors(client, upload):
    response = client.post("/api/autocode/deductive", json={})
    assert response.status_code == 400
    assert response.json()["detail"] == "Create at least one code first"

    client.post("/api/codes", json={"name": "Internet access"})
    response = client.post("/api/autocode/deductive", json={})
    assert response.status_code == 400
    assert response.json()["detail"] == "Upload documents first"

    upload("a.txt", TEXT)
    response = client.post("/api/autocode/deductive", json={"code_ids": ["nope-code"]})
    assert response.status_code == 404
    assert "nope-code" in response.json()["detail"]

    response = client.post("/api/autocode/deductive", json={"document_ids": ["nope-doc"]})
    assert response.status_code == 404
    assert "nope-doc" in response.json()["detail"]

    assert client.post("/api/autocode/deductive", json={"top_k_per_code": 0}).status_code == 422
    assert client.post("/api/autocode/deductive", json={"threshold": 2}).status_code == 422

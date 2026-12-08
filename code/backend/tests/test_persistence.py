"""Data saved in the SQLite file must come back after a restart."""

from fastapi.testclient import TestClient

from app.coding import CodingStore
from app.db import Database
from app.embedding import EmbeddingService
from app.main import app
from app.parser import Sentence
from app.search import SentenceStore
from tests.fakes import KeywordEmbeddingModel


def reopen(path):
    """Open the file again, as the app does when it starts."""
    db = Database(path)
    return db, SentenceStore(db), CodingStore(db)


def test_documents_and_vectors_survive_restart(tmp_path):
    path = tmp_path / "qdat.db"
    db, store, _ = reopen(path)
    sentences = [Sentence(0, "Hello there.", 0, 12), Sentence(1, "Bye now.", 13, 21)]
    vectors = [[0.6, 0.8], [1.0, 0.0]]
    first = store.add_document("a.txt", "Hello there. Bye now.", sentences, vectors)
    store.add_document("b.txt", "", [], [])
    db.close()

    db, store, _ = reopen(path)
    assert [d.filename for d in store.list_documents()] == ["a.txt", "b.txt"]
    loaded = store.get_document(first.id)
    assert loaded.sentences == sentences
    assert [v for _, _, v in store.iter_sentences()] == vectors
    assert store.search([1.0, 0.0], top_k=1)[0].text == "Bye now."
    db.close()


def test_codes_and_annotations_survive_restart(tmp_path):
    path = tmp_path / "qdat.db"
    db, _, coding = reopen(path)
    parent = coding.create_code("Access", description="getting online")
    child = coding.create_code("Cost", parent_id=parent.id)
    doomed = coding.create_code("Old")
    coding.update_code(child.id, color="#123456")
    kept = coding.add_annotation("doc2", child.id, 5, 9, "fees", notes="check")
    coding.add_annotation("doc1", parent.id, 0, 4, "wifi")
    rejected = coding.add_annotation(
        "doc1", parent.id, 10, 14, "slow", is_ai_suggested=True, is_verified=False
    )
    coding.reject_annotation(rejected.id)
    coding.update_annotation(kept.id, is_verified=False, notes=None)
    coding.delete_code(doomed.id)
    db.close()

    db, _, coding = reopen(path)
    assert [c.name for c in coding.list_codes()] == ["Access", "Cost"]
    cost = coding.get_code(child.id)
    assert cost.parent_id == parent.id and cost.color == "#123456"
    assert coding.get_code(parent.id).description == "getting online"
    # Annotations stay grouped by the document annotated first.
    assert [a.selected_text for a in coding.list_annotations()] == ["fees", "wifi"]
    restored = coding.get_annotation(kept.id)
    assert restored.is_verified is False and restored.notes is None
    assert coding.is_rejected(parent.id, "doc1", 10, 14)
    # The color palette keeps counting codes created before the restart.
    assert coding.create_code("New").color == "#4b72a6"
    db.close()


def test_api_data_survives_restart(tmp_path):
    path = tmp_path / "qdat.db"
    app.state.embedding_service = EmbeddingService(KeywordEmbeddingModel())

    db, app.state.store, app.state.coding_store = reopen(path)
    client = TestClient(app)
    doc = client.post(
        "/api/documents",
        files={"file": ("notes.txt", b"The wifi is slow. Rent is high.", "text/plain")},
    ).json()
    code = client.post("/api/codes", json={"name": "Internet"}).json()
    response = client.post(
        "/api/annotations",
        json={
            "document_id": doc["id"],
            "code_id": code["id"],
            "start_char": 0,
            "end_char": 17,
        },
    )
    assert response.status_code in (200, 201), response.text
    db.close()

    db, app.state.store, app.state.coding_store = reopen(path)
    client = TestClient(app)
    assert [d["id"] for d in client.get("/api/documents").json()] == [doc["id"]]
    assert client.get(f"/api/documents/{doc['id']}").json()["text"].startswith("The wifi")
    assert [c["name"] for c in client.get("/api/codes").json()] == ["Internet"]
    annotations = client.get("/api/annotations").json()
    assert [a["code_id"] for a in annotations] == [code["id"]]
    hits = client.post("/api/search", json={"query": "wifi", "top_k": 1}).json()
    assert hits["results"][0]["document_id"] == doc["id"]
    db.close()


def test_rolled_back_change_is_not_saved(tmp_path):
    db = Database(tmp_path / "qdat.db")
    try:
        with db.transaction() as conn:
            conn.execute("INSERT INTO meta (key, value) VALUES ('x', '1')")
            raise RuntimeError("boom")
    except RuntimeError:
        pass
    assert db.get_meta("x") is None
    db.close()

"""Several projects, each with its own documents, codes and undo history."""

import json

import pytest
from fastapi.testclient import TestClient

from app.db import Database
from app.embedding import EmbeddingService
from app.main import app, use_project
from app.projects import ProjectManager
from app.search import SentenceStore
from tests.fakes import KeywordEmbeddingModel


@pytest.fixture
def projects(tmp_path):
    """A test client whose projects live in tmp_path, as after a fresh install."""
    app.state.embedding_service = EmbeddingService(KeywordEmbeddingModel())
    manager = ProjectManager(tmp_path / "qdat.db")
    app.state.projects = manager
    use_project(app, manager.active.id)
    yield TestClient(app), manager, tmp_path
    manager.close()
    del app.state.projects


def upload(client, name, text):
    response = client.post("/api/documents", files={"file": (name, text.encode(), "text/plain")})
    assert response.status_code == 200, response.text
    return response.json()


def test_existing_database_becomes_the_default_project(tmp_path):
    from app.parser import Sentence

    db = Database(tmp_path / "qdat.db")
    SentenceStore(db).add_document("old.txt", "Hi.", [Sentence(0, "Hi.", 0, 3)], [[1.0]])
    db.close()

    manager = ProjectManager(tmp_path / "qdat.db")
    assert [p.name for p in manager.list()] == ["My project"]
    store = SentenceStore(manager.open(manager.active.id))
    assert [d.filename for d in store.list_documents()] == ["old.txt"]
    manager.close()
    registry = json.loads((tmp_path / "projects.json").read_text())
    assert registry["projects"][0]["file"] == "qdat.db"


def test_projects_keep_their_data_apart(projects):
    client, _, _ = projects
    first_id = client.get("/api/projects").json()["active_id"]
    upload(client, "a.txt", "The wifi is slow.")
    client.post("/api/codes", json={"name": "Internet"})

    response = client.post("/api/projects", json={"name": "Second study"})
    assert response.status_code == 201
    body = response.json()
    second_id = body["active_id"]
    assert second_id != first_id
    assert [p["name"] for p in body["projects"]] == ["My project", "Second study"]
    assert client.get("/api/documents").json() == []
    assert client.get("/api/codes").json() == []
    assert client.post("/api/search", json={"query": "wifi"}).json()["results"] == []
    upload(client, "b.txt", "Rent is high.")

    client.post(f"/api/projects/{first_id}/open")
    assert [d["filename"] for d in client.get("/api/documents").json()] == ["a.txt"]
    assert [c["name"] for c in client.get("/api/codes").json()] == ["Internet"]


def test_each_project_has_its_own_undo_history(projects):
    client, _, _ = projects
    first_id = client.get("/api/projects").json()["active_id"]
    client.post("/api/codes", json={"name": "Internet"})
    second_id = client.post("/api/projects", json={"name": "Second"}).json()["active_id"]
    assert client.get("/api/history").json()["can_undo"] is False
    client.post("/api/codes", json={"name": "Cost"})

    client.post(f"/api/projects/{first_id}/open")
    assert client.get("/api/history").json()["undo_label"] == "create code"
    client.post("/api/undo")
    assert client.get("/api/codes").json() == []

    client.post(f"/api/projects/{second_id}/open")
    assert [c["name"] for c in client.get("/api/codes").json()] == ["Cost"]


def test_open_project_is_remembered_after_restart(projects):
    client, manager, tmp_path = projects
    second_id = client.post("/api/projects", json={"name": "Second"}).json()["active_id"]
    upload(client, "b.txt", "Rent is high.")
    manager.close()

    again = ProjectManager(tmp_path / "qdat.db")
    assert again.active.id == second_id
    store = SentenceStore(again.open(second_id))
    assert [d.filename for d in store.list_documents()] == ["b.txt"]
    again.close()
    assert (tmp_path / "projects" / f"{second_id}.db").exists()


def test_project_names_and_errors(projects):
    client, _, _ = projects
    first_id = client.get("/api/projects").json()["active_id"]
    assert client.post("/api/projects", json={"name": "  "}).status_code == 422
    assert client.post("/api/projects", json={"name": "my PROJECT"}).status_code == 409
    assert client.post("/api/projects/nope/open").status_code == 404

    renamed = client.patch(f"/api/projects/{first_id}", json={"name": "Rural study"})
    assert renamed.status_code == 200
    assert renamed.json()["projects"][0]["name"] == "Rural study"
    # Project actions are not undo steps.
    assert client.get("/api/history").json()["can_undo"] is False

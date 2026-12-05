"""Shared pytest fixtures. They never load the real embedding model."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from app.coding import CodingStore
from app.embedding import EmbeddingService
from app.main import app
from app.search import SentenceStore
from tests.fakes import KeywordEmbeddingModel


@pytest.fixture
def client() -> TestClient:
    """A test client with fresh, empty stores and the keyword fake model.

    TestClient is used without a `with` block so the startup lifespan, which
    loads MiniLM, never runs.
    """
    app.state.embedding_service = EmbeddingService(KeywordEmbeddingModel())
    app.state.store = SentenceStore()
    app.state.coding_store = CodingStore()
    return TestClient(app)


@pytest.fixture
def upload(client: TestClient) -> Callable[[str, str], dict]:
    """Return a function that uploads a text document and returns its JSON."""

    def _upload(filename: str, text: str) -> dict:
        response = client.post(
            "/api/documents",
            files={"file": (filename, text.encode("utf-8"), "text/plain")},
        )
        assert response.status_code == 200, response.text
        return response.json()

    return _upload

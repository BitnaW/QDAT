"""Test doubles that stand in for the real embedding model."""

import re

from app.embedding.model import EmbeddingModel


class KeywordEmbeddingModel(EmbeddingModel):
    """Deterministic fake: one dimension per keyword group plus a small constant."""

    GROUPS = {
        "internet": ["internet", "broadband", "connection", "wifi", "online", "fiber"],
        "cost": ["cost", "afford", "price", "expensive", "money", "bill"],
        "trust": ["trust", "neighbors", "community", "together", "help"],
        "roads": ["roads", "road", "winter", "snow", "drive", "commute"],
    }

    def _vector(self, text: str) -> list[float]:
        """Count the words from each group, then add 0.05 so no vector is all zeros."""
        words = re.split(r"[^a-z]+", text.lower())
        vector = [
            float(sum(1 for word in words if word in keywords))
            for keywords in self.GROUPS.values()
        ]
        vector.append(0.05)
        return vector

    def encode_text_units(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def encode_query(self, text: str) -> list[float]:
        return self._vector(text)

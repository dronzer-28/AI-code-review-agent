from __future__ import annotations

import httpx


class Embedder:
    _MODEL = "nomic-embed-text"
    _DIMS = 768
    _BATCH_SIZE = 50

    def __init__(self, ollama_host: str = "http://localhost:11434") -> None:
        self._host = ollama_host.rstrip("/")
        self._client = httpx.Client(timeout=120.0)

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        results: list[list[float]] = []
        for i in range(0, len(texts), self._BATCH_SIZE):
            batch = texts[i : i + self._BATCH_SIZE]
            resp = self._client.post(
                f"{self._host}/api/embed",
                json={"model": self._MODEL, "input": batch},
            )
            resp.raise_for_status()
            results.extend(resp.json()["embeddings"])
        return results

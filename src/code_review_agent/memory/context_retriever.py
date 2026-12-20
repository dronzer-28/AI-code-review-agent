from __future__ import annotations

from typing import Any

from .embedder import Embedder
from .tiger_client import TigerMemoryClient


class ContextRetriever:
    """Merges vector and full-text search results via Reciprocal Rank Fusion.

    RRF score = Σ 1/(k + rank_i) where k=60 is the standard smoothing constant.
    Chunks are identified by (repo, file_path, chunk_index) so duplicates from
    the two result lists are correctly collapsed before scoring.
    """

    _RRF_K = 60

    def __init__(self, embedder: Embedder, tiger_client: TigerMemoryClient) -> None:
        self._embedder = embedder
        self._tiger = tiger_client

    async def retrieve(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        embedding = self._embedder.embed([query])[0]

        # Fetch more candidates than top_k so RRF has material to rerank
        fetch_limit = max(top_k * 4, 20)
        vector_hits, fts_hits = await _gather(
            self._tiger.vector_search(embedding, limit=fetch_limit),
            self._tiger.fts_search(query, limit=fetch_limit),
        )

        scores: dict[tuple, float] = {}
        meta: dict[tuple, dict[str, Any]] = {}

        for rank, row in enumerate(vector_hits, start=1):
            key = (row["repo"], row["file_path"], row["chunk_index"])
            scores[key] = scores.get(key, 0.0) + 1.0 / (self._RRF_K + rank)
            meta[key] = row

        for rank, row in enumerate(fts_hits, start=1):
            key = (row["repo"], row["file_path"], row["chunk_index"])
            scores[key] = scores.get(key, 0.0) + 1.0 / (self._RRF_K + rank)
            meta[key] = row

        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        results = []
        for key, score in ranked[:top_k]:
            entry = dict(meta[key])
            entry["rrf_score"] = score
            results.append(entry)
        return results


async def _gather(coro1, coro2):
    import asyncio
    return await asyncio.gather(coro1, coro2)

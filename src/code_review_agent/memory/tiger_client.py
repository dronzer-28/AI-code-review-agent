from __future__ import annotations

from typing import Any

import asyncpg


class TigerMemoryClient:
    """asyncpg-backed client for the code_chunks vector table.

    Uses a connection pool so concurrent queries (vector + FTS via
    asyncio.gather) each get their own connection.
    """

    def __init__(self, database_url: str, min_pool: int = 2, max_pool: int = 5) -> None:
        self._database_url = database_url
        self._pool: asyncpg.Pool | None = None
        self._min_pool = min_pool
        self._max_pool = max_pool

    async def _get_pool(self) -> asyncpg.Pool:
        if self._pool is None or self._pool._closed:
            self._pool = await asyncpg.create_pool(
                self._database_url,
                min_size=self._min_pool,
                max_size=self._max_pool,
            )
        return self._pool

    async def close(self) -> None:
        if self._pool is not None and not self._pool._closed:
            await self._pool.close()
        self._pool = None

    async def upsert_chunks(self, chunks: list[dict[str, Any]]) -> None:
        """Insert or replace chunks identified by (repo, file_path, chunk_index)."""
        if not chunks:
            return
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            await conn.executemany(
                """
                INSERT INTO code_chunks
                    (repo, file_path, chunk_index, content, embedding, symbol, start_line, end_line)
                VALUES ($1, $2, $3, $4, $5::vector, $6, $7, $8)
                ON CONFLICT (repo, file_path, chunk_index)
                DO UPDATE SET
                    content    = EXCLUDED.content,
                    embedding  = EXCLUDED.embedding,
                    symbol     = EXCLUDED.symbol,
                    start_line = EXCLUDED.start_line,
                    end_line   = EXCLUDED.end_line
                """,
                [
                    (
                        c["repo"],
                        c["file_path"],
                        c["chunk_index"],
                        c["content"],
                        str(c["embedding"]),
                        c.get("symbol"),
                        c.get("start_line"),
                        c.get("end_line"),
                    )
                    for c in chunks
                ],
            )

    async def vector_search(
        self, query_embedding: list[float], limit: int = 10
    ) -> list[dict[str, Any]]:
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT repo, file_path, chunk_index, content,
                       embedding <=> $1::vector AS distance
                FROM code_chunks
                ORDER BY distance
                LIMIT $2
                """,
                str(query_embedding),
                limit,
            )
            return [dict(r) for r in rows]

    async def fts_search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT repo, file_path, chunk_index, content,
                       ts_rank(to_tsvector('english', content),
                               plainto_tsquery('english', $1)) AS rank
                FROM code_chunks
                WHERE to_tsvector('english', content) @@ plainto_tsquery('english', $1)
                ORDER BY rank DESC
                LIMIT $2
                """,
                query,
                limit,
            )
            return [dict(r) for r in rows]

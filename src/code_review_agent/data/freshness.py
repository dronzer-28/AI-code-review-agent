from __future__ import annotations

import hashlib

import asyncpg


class FileTracker:
    """Tracks per-file SHA-256 hashes in repo_file_index to avoid redundant re-embedding.

    Lazy connection mirrors the pattern used in TigerMemoryClient.
    """

    def __init__(self, database_url: str) -> None:
        self._database_url = database_url
        self._conn: asyncpg.Connection | None = None

    async def _get_conn(self) -> asyncpg.Connection:
        if self._conn is None or self._conn.is_closed():
            self._conn = await asyncpg.connect(self._database_url)
        return self._conn

    async def close(self) -> None:
        if self._conn is not None and not self._conn.is_closed():
            await self._conn.close()
        self._conn = None

    async def should_reindex(self, repo: str, file_path: str, content: str) -> bool:
        """Return True when the file has changed or has never been indexed."""
        incoming_hash = hashlib.sha256(content.encode()).hexdigest()
        conn = await self._get_conn()
        row = await conn.fetchrow(
            "SELECT sha256 FROM repo_file_index WHERE repo = $1 AND file_path = $2",
            repo,
            file_path,
        )
        if row is None:
            return True
        return row["sha256"] != incoming_hash

    async def update_index(self, repo: str, file_path: str, sha256: str) -> None:
        conn = await self._get_conn()
        await conn.execute(
            """
            INSERT INTO repo_file_index (repo, file_path, sha256)
            VALUES ($1, $2, $3)
            ON CONFLICT (repo, file_path)
            DO UPDATE SET sha256 = EXCLUDED.sha256
            """,
            repo,
            file_path,
            sha256,
        )

"""Postgres persistence for reviews, findings and HITL items (asyncpg, shared events pool)."""
from __future__ import annotations

from typing import Any

from ..observability.events import get_events_pool

_REVIEW_COLS = (
    "review_id, pr_number, repo, status, total_findings, overall_confidence, cost_usd, created_at"
)


def _pool():
    pool = get_events_pool()
    if pool is None:
        raise RuntimeError("Database pool not initialised")
    return pool


async def start_review(review_id: str, pr_number: int, repo: str, commit_sha: str) -> None:
    async with _pool().acquire() as conn:
        await conn.execute(
            """
            INSERT INTO pr_review_records (review_id, pr_number, repo, status, commit_sha)
            VALUES ($1, $2, $3, 'in_progress', $4)
            ON CONFLICT (review_id) DO UPDATE SET status = 'in_progress', updated_at = now()
            """,
            review_id, pr_number, repo, commit_sha,
        )


async def complete_review(
    review_id: str, result: dict[str, Any], duration_seconds: float, cost_usd: float
) -> None:
    findings = result.get("findings", [])
    hitl_required = bool(result.get("hitl_required"))
    async with _pool().acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                """
                UPDATE pr_review_records
                SET status = $2, commit_sha = COALESCE(NULLIF($3, ''), commit_sha),
                    total_findings = $4, overall_confidence = $5,
                    cost_usd = $6, duration_seconds = $7, updated_at = now()
                WHERE review_id = $1
                """,
                review_id,
                result.get("status", "completed"),
                result.get("commit_sha", ""),
                len(findings),
                float(result.get("overall_confidence", 0.0)),
                cost_usd,
                duration_seconds,
            )
            await conn.execute("DELETE FROM finding_records WHERE review_id = $1", review_id)
            if findings:
                await conn.executemany(
                    """
                    INSERT INTO finding_records
                        (review_id, agent_type, file_path, line_start, line_end, severity,
                         category, summary, suggestion, confidence, rationale, agreed_by)
                    VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)
                    """,
                    [
                        (review_id, f.agent_type, f.file, f.line_start, f.line_end, f.severity,
                         f.category, f.summary, f.suggestion, f.confidence, f.rationale,
                         list(f.agreed_by))
                        for f in findings
                    ],
                )
            if hitl_required:
                has_critical = any(f.severity == "critical" for f in findings)
                reason = (
                    "critical finding requires human approval"
                    if has_critical
                    else f"low confidence ({result.get('overall_confidence', 0.0):.0%})"
                )
                await conn.execute(
                    "INSERT INTO hitl_reviews (review_id, status, reason) VALUES ($1, 'pending', $2)",
                    review_id, reason,
                )


async def fail_review(review_id: str, duration_seconds: float) -> None:
    async with _pool().acquire() as conn:
        await conn.execute(
            "UPDATE pr_review_records SET status='failed', duration_seconds=$2, updated_at=now() "
            "WHERE review_id=$1",
            review_id, duration_seconds,
        )


async def get_review_cost(review_id: str) -> float:
    async with _pool().acquire() as conn:
        return float(
            await conn.fetchval(
                "SELECT COALESCE(SUM(cost_usd), 0) FROM agent_events WHERE review_id = $1",
                review_id,
            )
        )


async def list_reviews(repo: str | None, limit: int, offset: int) -> list[dict[str, Any]]:
    async with _pool().acquire() as conn:
        rows = await conn.fetch(
            f"SELECT {_REVIEW_COLS} FROM pr_review_records "
            "WHERE ($1::text IS NULL OR repo = $1) ORDER BY created_at DESC LIMIT $2 OFFSET $3",
            repo, limit, offset,
        )
    return [dict(r) for r in rows]


async def get_review(review_id: str) -> dict[str, Any] | None:
    async with _pool().acquire() as conn:
        row = await conn.fetchrow(
            f"SELECT {_REVIEW_COLS}, commit_sha, duration_seconds, updated_at "
            "FROM pr_review_records WHERE review_id = $1",
            review_id,
        )
        if row is None:
            return None
        findings = await conn.fetch(
            "SELECT id, agent_type, file_path, line_start, line_end, severity, category, summary, "
            "suggestion, confidence, rationale, agreed_by FROM finding_records "
            "WHERE review_id = $1 ORDER BY id",
            review_id,
        )
    out = dict(row)
    out["findings"] = [dict(f) for f in findings]
    return out


async def list_pending_hitl() -> list[dict[str, Any]]:
    async with _pool().acquire() as conn:
        rows = await conn.fetch(
            "SELECT id, review_id, status, reason, created_at FROM hitl_reviews "
            "WHERE status = 'pending' ORDER BY created_at"
        )
    return [dict(r) for r in rows]


async def get_hitl(hitl_id: int) -> dict[str, Any] | None:
    async with _pool().acquire() as conn:
        row = await conn.fetchrow(
            "SELECT id, review_id, status, reason, created_at FROM hitl_reviews WHERE id = $1",
            hitl_id,
        )
    return dict(row) if row else None


async def resolve_hitl(hitl_id: int, review_id: str, hitl_status: str, review_status: str) -> None:
    async with _pool().acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                "UPDATE hitl_reviews SET status=$2, resolved_at=now() WHERE id=$1",
                hitl_id, hitl_status,
            )
            await conn.execute(
                "UPDATE pr_review_records SET status=$2, updated_at=now() WHERE review_id=$1",
                review_id, review_status,
            )


async def add_feedback(
    finding_id: int, review_id: str, decision: str, comment: str | None, reviewer: str | None
) -> None:
    async with _pool().acquire() as conn:
        await conn.execute(
            "INSERT INTO hitl_feedback (finding_id, review_id, decision, comment, reviewer) "
            "VALUES ($1,$2,$3,$4,$5)",
            finding_id, review_id, decision, comment, reviewer,
        )

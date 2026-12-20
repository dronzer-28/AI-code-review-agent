-- Active: 1793096336874@@localhost@5433@review_agent
"""End-to-end test: webhook → Redis → ARQ → LangGraph → GitHub.

Requires: Redis (6379), Postgres (5433), Groq API key, GitHub token.
Run:  .venv/bin/python tests/integration/test_e2e_review.py
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import sys
import time

# Load .env before anything else
from dotenv import load_dotenv
load_dotenv()

PR_NUMBER = 1
REPO = "dronzer-28/httpx"
COMMIT_SHA = "ea4bd71"
DELIVERY_ID = f"e2e-test-{int(time.time())}"
WEBHOOK_SECRET = "e2e-test-secret"

REDIS_URL = "redis://localhost:6379"
DB_URL = "postgresql://review_agent:review_agent@localhost:5433/review_agent"


def build_webhook_payload() -> dict:
    return {
        "action": "opened",
        "pull_request": {
            "number": PR_NUMBER,
            "head": {"sha": COMMIT_SHA, "ref": "fix/ssl-verify-cert"},
            "base": {"ref": "master"},
        },
        "repository": {"full_name": REPO},
        "sender": {"login": "dronzer-28"},
    }


def sign(body: bytes, secret: str) -> str:
    sig = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return f"sha256={sig}"


async def main():
    github_token = os.environ.get("GITHUB_TOKEN")
    groq_key = os.environ.get("GROQ_API_KEY")
    if not github_token:
        print("ERROR: GITHUB_TOKEN not set in .env")
        sys.exit(1)
    if not groq_key:
        print("ERROR: GROQ_API_KEY not set in .env")
        sys.exit(1)

    # Set env vars the config needs
    os.environ["REDIS_URL"] = REDIS_URL
    os.environ["DATABASE_URL"] = DB_URL
    os.environ["GITHUB_WEBHOOK_SECRET"] = WEBHOOK_SECRET
    os.environ["LLM_PROVIDER"] = "groq"

    print(f"=== E2E Review Test ===")
    print(f"PR: {REPO}#{PR_NUMBER}  commit: {COMMIT_SHA}")
    print(f"LLM: groq ({os.environ.get('GROQ_MODEL', 'openai/gpt-oss-120b')})")
    print()

    # --- Step 1: Init events DB ---
    from code_review_agent.observability.events import init_events_db
    await init_events_db(DB_URL)
    print("[1/5] Events DB connected")

    # --- Step 2: Send webhook ---
    from starlette.testclient import TestClient
    from code_review_agent.app import create_app

    app = create_app()
    payload = build_webhook_payload()
    body = json.dumps(payload).encode()

    with TestClient(app) as client:
        resp = client.post(
            "/webhook/github",
            content=body,
            headers={
                "X-GitHub-Event": "pull_request",
                "X-GitHub-Delivery": DELIVERY_ID,
                "X-Hub-Signature-256": sign(body, WEBHOOK_SECRET),
                "Content-Type": "application/json",
            },
        )
    print(f"[2/5] Webhook sent: {resp.status_code} {resp.text}")
    if resp.status_code != 202:
        print("ERROR: Webhook not accepted")
        sys.exit(1)

    # TestClient lifespan closed the events pool — re-init before engine run
    await init_events_db(DB_URL)

    # --- Step 3: Run the review job directly ---
    # Instead of starting a separate ARQ worker, invoke the engine directly.
    # The webhook already proved the enqueue path (tested in 14.9).
    # Pass flat payload matching WebhookEvent.model_dump() — not the raw
    # nested GitHub payload — because that's what the ARQ worker sends.
    print("[3/5] Running review via LangGraphEngine...")
    start_time = time.monotonic()

    from code_review_agent.config import load_config
    from code_review_agent.orchestrator.langgraph_engine import LangGraphEngine

    cfg = load_config()
    engine = LangGraphEngine(cfg)
    engine_payload = {
        "pr_number": PR_NUMBER,
        "repo": REPO,
        "commit_sha": COMMIT_SHA,
    }
    result = await engine.run(DELIVERY_ID, engine_payload)

    duration = time.monotonic() - start_time
    print(f"[4/5] Review complete in {duration:.1f}s")

    # Let fire-and-forget event inserts flush to Postgres
    await asyncio.sleep(1.0)
    print()

    # --- Step 4: Print results ---
    print(f"  Status:      {result.get('status')}")
    print(f"  HITL needed: {result.get('hitl_required')}")
    print(f"  Confidence:  {result.get('overall_confidence', 0):.0%}")
    print(f"  Agreements:  {result.get('agreement_count', 0)}")
    findings = result.get("findings", [])
    print(f"  Findings:    {len(findings)}")
    for f in findings:
        print(f"    [{f.severity}] {f.agent_type}/{f.category}: {f.summary[:80]}")
    print()
    statuses = result.get("specialist_statuses", {})
    print("  Specialist statuses:")
    for agent, status in statuses.items():
        print(f"    {agent}: {status}")
    print()

    # --- Step 5: Check events in Postgres ---
    from code_review_agent.observability.events import get_trace
    trace = await get_trace(DELIVERY_ID)
    print(f"[5/5] Events in Postgres: {len(trace)}")
    total_tokens_in = 0
    total_tokens_out = 0
    total_cost = 0.0
    for e in trace:
        if e.get("tokens_in"):
            total_tokens_in += e["tokens_in"]
        if e.get("tokens_out"):
            total_tokens_out += e["tokens_out"]
        if e.get("cost_usd"):
            total_cost += e["cost_usd"]
        print(f"  {e['event_type']:25s} agent={e.get('agent_type') or '-':12s} "
              f"tokens={e.get('tokens_in', 0) or 0}+{e.get('tokens_out', 0) or 0}  "
              f"cost=${e.get('cost_usd', 0) or 0:.4f}  "
              f"dur={e.get('duration_ms', 0) or 0}ms")

    print()
    print(f"  Total tokens: {total_tokens_in} in + {total_tokens_out} out")
    print(f"  Total cost:   ${total_cost:.4f}")
    print(f"  Duration:     {duration:.1f}s")
    print()
    print("=== Done ===")

    from code_review_agent.observability.events import close_events_db
    await close_events_db()


if __name__ == "__main__":
    asyncio.run(main())

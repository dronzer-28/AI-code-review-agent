"""Test hybrid retrieval against real code_chunks data.

Simulates the production retrieval path: a PR diff arrives, the system
extracts symbols and code from the diff, and queries RAG to ground the
specialist agents. Queries are the three types the retriever will see
in production:

  1. Symbol names  — extracted from diff hunk headers and changed lines
  2. Code snippets — the actual diff content, embedded for vector similarity
  3. Identifiers   — imports, function calls, type names from changed lines

Design reference (§3.5 The Retrieval Path):
  "Vector search catches meaning; full-text search catches exact names like
   function names, error codes, and config keys. The code uses both and
   merges the results."

Design reference (§L4 The Grounding Problem):
  "For each diff, fetch only the most relevant slices of the codebase and
   put those in the prompt."
"""

import asyncio

from src.code_review_agent.memory.embedder import Embedder
from src.code_review_agent.memory.tiger_client import TigerMemoryClient
from src.code_review_agent.memory.context_retriever import ContextRetriever

DB_URL = "postgresql://review_agent:review_agent@localhost:5433/review_agent"

# ---------------------------------------------------------------------------
# Real diffs from httpx repo, each producing the query types the retriever
# would actually receive in production.
# ---------------------------------------------------------------------------

SCENARIOS = [
    {
        "name": "PR #3699 — Expose FunctionAuth in __all__",
        "desc": "Diff touches _auth.py __all__ list. Retriever should surface FunctionAuth definition.",
        "queries": [
            # Symbol from diff hunk: the class being exported
            "FunctionAuth",
            # Identifier from changed line: the full __all__ list context
            '__all__ = ["Auth", "BasicAuth", "DigestAuth", "FunctionAuth", "NetRCAuth"]',
        ],
        "expect_in_results": ["FunctionAuth", "_auth.py"],
    },
    {
        "name": "PR #3571 — Fix proxy protocol f-string",
        "desc": "Diff touches AsyncHTTPTransport.__init__. Retriever should surface transport code.",
        "queries": [
            # Symbol from diff hunk header
            "AsyncHTTPTransport",
            # Actual code from the diff (what vector search sees)
            'raise ValueError(\n"Proxy protocol must be either \'http\', \'https\', \'socks5\', or \'socks5h\',"\nf" but got {proxy.url.scheme!r}.")',
            # Identifier: related symbol a reviewer would want context on
            "proxy.url.scheme",
        ],
        "expect_in_results": ["AsyncHTTPTransport", "_transports"],
    },
    {
        "name": "Hypothetical: someone modifies Client._send_handling_auth",
        "desc": "A realistic review scenario — specialist needs auth flow + redirect logic.",
        "queries": [
            # Symbol from diff hunk header
            "_send_handling_auth",
            # Identifiers from the function body (imports/calls a reviewer needs)
            "Auth.auth_flow",
            # Related symbol the reviewer would want
            "_send_handling_redirects",
        ],
        "expect_in_results": ["_send_handling_auth", "auth_flow"],
    },
]


def print_results(query: str, results: list[dict]) -> None:
    print(f"  Query: {query[:90]}{'...' if len(query) > 90 else ''}")
    if not results:
        print("    (no results)")
        return
    for r in results:
        symbol = r.get("symbol") or ""
        content_preview = r["content"][:100].replace("\n", " ")
        print(
            f"    {r['file_path']:30s}  chunk={r['chunk_index']:<3d}  "
            f"rrf={r['rrf_score']:.4f}  {symbol}"
        )
        print(f"      {content_preview}...")
    print()


async def main():
    embedder = Embedder()
    tiger = TigerMemoryClient(DB_URL)
    retriever = ContextRetriever(embedder, tiger)

    for scenario in SCENARIOS:
        print(f"\n{'='*80}")
        print(f"{scenario['name']}")
        print(f"{'='*80}")

        all_results: list[dict] = []
        for query in scenario["queries"]:
            results = await retriever.retrieve(query, top_k=3)
            all_results.extend(results)
            print_results(query, results)

        # Check if expected content appeared somewhere in results
        found = set()
        for r in all_results:
            text = f"{r.get('symbol', '')} {r['file_path']} {r['content']}"
            for expected in scenario["expect_in_results"]:
                if expected.lower() in text.lower():
                    found.add(expected)

        missing = set(scenario["expect_in_results"]) - found
        if missing:
            print(f"  ⚠ MISSING expected: {missing}")
        else:
            print(f"  ✓ All expected content found: {scenario['expect_in_results']}")

    await tiger.close()


if __name__ == "__main__":
    asyncio.run(main())

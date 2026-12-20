from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import tree_sitter_python as tspython
from tree_sitter import Language, Parser, Node

from ..memory.embedder import Embedder
from ..memory.tiger_client import TigerMemoryClient

PY_LANGUAGE = Language(tspython.language())

_MIN_CHARS = 40


@dataclass
class CodeChunk:
    content: str
    symbol: str | None
    start_line: int
    end_line: int


def _get_text(source: bytes, node: Node) -> str:
    return source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")


def _extract_name(node: Node) -> str | None:
    name_node = node.child_by_field_name("name")
    return name_node.text.decode() if name_node else None


def _chunk_class(source: bytes, node: Node) -> list[CodeChunk]:
    """Split a class into preamble + individual methods."""
    class_name = _extract_name(node) or "UnknownClass"
    body = node.child_by_field_name("body")
    if body is None:
        return [CodeChunk(
            content=_get_text(source, node),
            symbol=class_name,
            start_line=node.start_point[0] + 1,
            end_line=node.end_point[0] + 1,
        )]

    chunks: list[CodeChunk] = []
    preamble_parts: list[str] = []

    # Class signature + decorators (everything before the body)
    class_header = source[node.start_byte : body.start_byte].decode("utf-8", errors="replace")
    preamble_parts.append(class_header.rstrip())

    for child in body.children:
        if child.type == "function_definition":
            method_name = _extract_name(child) or "unknown"
            chunks.append(CodeChunk(
                content=_get_text(source, child),
                symbol=f"{class_name}.{method_name}",
                start_line=child.start_point[0] + 1,
                end_line=child.end_point[0] + 1,
            ))
        elif child.type == "decorated_definition":
            inner = None
            for c in child.children:
                if c.type == "function_definition":
                    inner = c
                    break
            if inner:
                method_name = _extract_name(inner) or "unknown"
                chunks.append(CodeChunk(
                    content=_get_text(source, child),
                    symbol=f"{class_name}.{method_name}",
                    start_line=child.start_point[0] + 1,
                    end_line=child.end_point[0] + 1,
                ))
            else:
                preamble_parts.append(_get_text(source, child))
        elif child.type not in ("newline", "indent", "dedent", "NEWLINE", "INDENT", "DEDENT"):
            text = _get_text(source, child).strip()
            if text:
                preamble_parts.append(text)

    preamble = "\n".join(preamble_parts).strip()
    if len(preamble) >= _MIN_CHARS:
        chunks.insert(0, CodeChunk(
            content=preamble,
            symbol=class_name,
            start_line=node.start_point[0] + 1,
            end_line=body.start_point[0] + 1,
        ))

    return chunks


def _chunk_source(source: str) -> list[CodeChunk]:
    """Parse source with tree-sitter and extract code-aware chunks."""
    source_bytes = source.encode("utf-8")
    parser = Parser(PY_LANGUAGE)
    tree = parser.parse(source_bytes)

    chunks: list[CodeChunk] = []
    header_parts: list[str] = []

    for child in tree.root_node.children:
        if child.type == "function_definition":
            name = _extract_name(child) or "unknown"
            chunks.append(CodeChunk(
                content=_get_text(source_bytes, child),
                symbol=name,
                start_line=child.start_point[0] + 1,
                end_line=child.end_point[0] + 1,
            ))
        elif child.type == "decorated_definition":
            inner = None
            for c in child.children:
                if c.type in ("function_definition", "class_definition"):
                    inner = c
                    break
            if inner and inner.type == "class_definition":
                chunks.extend(_chunk_class(source_bytes, inner))
            elif inner and inner.type == "function_definition":
                name = _extract_name(inner) or "unknown"
                chunks.append(CodeChunk(
                    content=_get_text(source_bytes, child),
                    symbol=name,
                    start_line=child.start_point[0] + 1,
                    end_line=child.end_point[0] + 1,
                ))
            else:
                header_parts.append(_get_text(source_bytes, child))
        elif child.type == "class_definition":
            chunks.extend(_chunk_class(source_bytes, child))
        elif child.type not in ("newline", "NEWLINE"):
            text = _get_text(source_bytes, child).strip()
            if text:
                header_parts.append(text)

    header = "\n".join(header_parts).strip()
    if len(header) >= _MIN_CHARS:
        chunks.insert(0, CodeChunk(
            content=header,
            symbol="__module__",
            start_line=1,
            end_line=tree.root_node.children[0].start_point[0] + 1 if tree.root_node.children else 1,
        ))

    return [c for c in chunks if len(c.content) >= _MIN_CHARS]


async def ingest_repo(
    repo_path: Path,
    repo_name: str,
    embedder: Embedder,
    tiger_client: TigerMemoryClient,
) -> int:
    py_files = sorted(repo_path.rglob("*.py"))
    all_chunks: list[dict[str, Any]] = []

    for py_file in py_files:
        try:
            source = py_file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        rel_path = str(py_file.relative_to(repo_path))
        parsed_chunks = _chunk_source(source)
        for idx, chunk in enumerate(parsed_chunks):
            all_chunks.append(
                {
                    "repo": repo_name,
                    "file_path": rel_path,
                    "chunk_index": idx,
                    "content": chunk.content,
                    "symbol": chunk.symbol,
                    "start_line": chunk.start_line,
                    "end_line": chunk.end_line,
                }
            )

    if not all_chunks:
        return 0

    texts = [c["content"] for c in all_chunks]
    embeddings = embedder.embed(texts)

    for chunk, embedding in zip(all_chunks, embeddings):
        chunk["embedding"] = embedding

    await tiger_client.upsert_chunks(all_chunks)
    return len(all_chunks)

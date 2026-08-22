"""MCP server exposing a company's internal knowledge base to AI assistants.

Transports:
    * stdio (default) — for Claude Desktop, Cursor, and other local clients
    * HTTP             — `mcp-knowledge-base --transport http --port 8000`

Configuration (env vars):
    KB_DIR   — path to the Markdown knowledge base   (default: ./knowledge_base)
    KB_NAME  — display name shown to MCP clients     (default: "Company Knowledge Base")
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from fastmcp import FastMCP

from .index import KnowledgeBaseIndex

KB_DIR = Path(os.environ.get("KB_DIR", "knowledge_base"))
KB_NAME = os.environ.get("KB_NAME", "Company Knowledge Base")

mcp = FastMCP(KB_NAME)
index = KnowledgeBaseIndex(KB_DIR)

try:
    count = index.load()
except FileNotFoundError as exc:
    print(f"[mcp-knowledge-base] WARNING: {exc}", file=sys.stderr)
    count = 0


# ---------------------------------------------------------------------------
# Tools — actions the model can invoke
# ---------------------------------------------------------------------------

@mcp.tool
def search_knowledge_base(query: str, limit: int = 5, tag: str | None = None) -> list[dict]:
    """Search the company knowledge base with natural language or keywords.

    Use this FIRST whenever a question might be answered by internal
    documentation (processes, runbooks, policies, architecture, onboarding…).

    Args:
        query: Search terms, e.g. "deploy to production" or "vacation policy".
        limit: Max number of results (1–20, default 5).
        tag:   Optional tag filter, e.g. "deploy" or "security".

    Returns:
        Ranked list of hits with doc_id, title, tags, snippet and score.
        Pass a hit's doc_id to get_document() to read the full article.
    """
    limit = max(1, min(limit, 20))
    return index.search(query, limit=limit, tag=tag)


@mcp.tool
def get_document(doc_id: str) -> dict:
    """Fetch the full Markdown content of one knowledge-base article.

    Args:
        doc_id: The id returned by search_knowledge_base or list_documents,
                e.g. "engineering/deploy-guide".

    Returns:
        doc_id, title, tags, department, updated and the full markdown content.
    """
    doc = index.get(doc_id)
    if doc is None:
        return {"error": f"Document not found: {doc_id!r}. Try list_documents()."}
    return {**doc.metadata(), "content": doc.content}


@mcp.tool
def list_documents(tag: str | None = None, department: str | None = None) -> list[dict]:
    """List every article in the knowledge base, optionally filtered.

    Args:
        tag:        Only include documents carrying this tag.
        department: Only include documents from this department folder.

    Returns:
        List of document metadata (doc_id, title, tags, department, updated).
    """
    return index.list_documents(tag=tag, department=department)


@mcp.tool
def list_tags() -> dict[str, int]:
    """List all tags used across the knowledge base, with document counts."""
    return index.list_tags()


@mcp.tool
def reload_knowledge_base() -> dict:
    """Re-scan the knowledge-base directory to pick up new or edited articles.

    Returns:
        Number of documents now indexed.
    """
    return {"documents": index.load()}


@mcp.tool
def stats() -> dict:
    """Basic knowledge-base statistics (document count, tags, index age)."""
    import time

    return {
        "documents": len(index.documents),
        "tags": len(index.list_tags()),
        "kb_dir": str(index.root),
        "indexed_seconds_ago": round(time.time() - index.loaded_at, 1) if index.loaded_at else None,
    }


# ---------------------------------------------------------------------------
# Resources — content clients can subscribe to / browse
# ---------------------------------------------------------------------------

@mcp.resource("kb://index")
def kb_index_resource() -> str:
    """Human-readable index of the whole knowledge base."""
    lines = [f"# {KB_NAME} — {len(index.documents)} documents\n"]
    for meta in index.list_documents():
        tags = f" [{', '.join(meta['tags'])}]" if meta["tags"] else ""
        lines.append(f"- **{meta['title']}** (`{meta['doc_id']}`){tags}")
    return "\n".join(lines)


@mcp.resource("kb://documents/{doc_id}")
def kb_document_resource(doc_id: str) -> str:
    """Full Markdown content of a single knowledge-base document."""
    doc = index.get(doc_id)
    if doc is None:
        raise ValueError(f"Document not found: {doc_id}")
    return doc.content


# ---------------------------------------------------------------------------
# Prompts — ready-made workflows for the client
# ---------------------------------------------------------------------------

@mcp.prompt
def answer_from_knowledge_base(question: str) -> str:
    """Ground an answer in the knowledge base: searches first, then answers with citations."""
    hits = index.search(question, limit=5)
    context = "\n\n".join(
        f"### {h['title']} (doc_id: {h['doc_id']})\n{h['snippet']}" for h in hits
    )
    if not context:
        context = "(no relevant documents found)"
    return (
        "You are answering a question using the company's internal knowledge base.\n\n"
        f"Question: {question}\n\n"
        f"Relevant excerpts:\n{context}\n\n"
        "Instructions: answer concisely using ONLY the information above. "
        "Cite the doc_id of every document you use. If the excerpts are "
        "insufficient, say so and suggest calling get_document(doc_id) for "
        "the most promising document, or rephrasing the search."
    )


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="MCP server for an internal knowledge base")
    parser.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    if args.transport == "http":
        mcp.run(transport="http", host=args.host, port=args.port)
    else:
        mcp.run()  # stdio


if __name__ == "__main__":
    main()

"""Demo: drive the knowledge-base MCP server like an AI client would.

Run from the repo root:

    python examples/demo_client.py

It spawns the server over stdio, then exercises the tools, resources and
prompts, printing everything it does. No LLM required — this is exactly the
JSON-RPC traffic a real MCP client (Claude Desktop, Cursor, …) would send.
"""

import asyncio
import json
import os
import sys
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

ROOT = Path(__file__).resolve().parent.parent

env = dict(os.environ)
env["KB_DIR"] = str(ROOT / "knowledge_base")
env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")

transport = StdioTransport(
    command=sys.executable,
    args=["-m", "mcp_knowledge_base.server"],
    env=env,
)


def unwrap(call_result):
    """FastMCP wraps non-dict tool returns as {"result": ...}; dicts pass through."""
    sc = call_result.structured_content
    return sc["result"] if isinstance(sc, dict) and set(sc) == {"result"} else sc


def show(title: str, payload) -> None:
    print(f"\n{'=' * 70}\n{title}\n{'=' * 70}")
    if isinstance(payload, str):
        print(payload)
    else:
        print(json.dumps(payload, indent=2, ensure_ascii=False))


async def main() -> None:
    async with Client(transport) as client:
        # 1. What does the server offer?
        tools = await client.list_tools()
        show("TOOLS EXPOSED BY THE SERVER", [t.name for t in tools])

        # 2. Search like a user asking "how do I deploy?"
        result = await client.call_tool(
            "search_knowledge_base", {"query": "how do I deploy to production?"}
        )
        show("SEARCH: 'how do I deploy to production?'", unwrap(result))

        # 3. Open the top hit in full.
        top = unwrap(result)[0]
        doc = await client.call_tool("get_document", {"doc_id": top["doc_id"]})
        show(f"FULL DOCUMENT: {top['doc_id']}", unwrap(doc))

        # 4. Filtered listing + tags.
        docs = await client.call_tool("list_documents", {"department": "hr"})
        show("LIST: all HR documents", unwrap(docs))
        tags = await client.call_tool("list_tags", {})
        show("ALL TAGS", unwrap(tags))

        # 5. Browse a resource.
        resource = await client.read_resource("kb://index")
        show("RESOURCE kb://index", resource[0].text)

        # 6. Render the grounded-answer prompt.
        prompt = await client.get_prompt(
            "answer_from_knowledge_base", {"question": "How many vacation days do I get?"}
        )
        show("PROMPT answer_from_knowledge_base('How many vacation days do I get?')",
             prompt.messages[0].content.text)


if __name__ == "__main__":
    asyncio.run(main())

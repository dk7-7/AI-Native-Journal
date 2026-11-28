"""Read-only MCP server (stdio and streamable HTTP) authenticated via UserApiKey."""

import argparse
import asyncio
import hashlib
import json
import os
import sys
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.tools.cms_tools import (
    ToolContext,
    get_article,
    search_articles,
    search_knowledge,
    search_media,
)
from app.db.models.auth_tokens import UserApiKey
from app.db.models.user import User
from app.db.session import async_session_factory, get_db
from fastapi import Depends

MCP_READ_ONLY_TOOLS = [
    {
        "name": "search_content",
        "description": "Search published articles (and own drafts) by keyword.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "default": 10},
            },
            "required": ["query"],
        },
    },
    {
        "name": "search_knowledge",
        "description": "Hybrid RAG search across accessible knowledge documents.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "default": 5},
            },
            "required": ["query"],
        },
    },
    {
        "name": "search_media",
        "description": "Hybrid search across the caller's media library.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "default": 10},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_article",
        "description": "Fetch an article by content_id (enforces published/ownership visibility).",
        "inputSchema": {
            "type": "object",
            "properties": {"content_id": {"type": "string"}},
            "required": ["content_id"],
        },
    },
]


async def authenticate_api_key(db: AsyncSession, raw_key: Optional[str]) -> User:
    if not raw_key:
        raise HTTPException(status_code=401, detail="Missing API key.")
    token = raw_key.replace("Bearer ", "").strip()
    if not token:
        raise HTTPException(status_code=401, detail="Empty API key.")
    key_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    key_row = (
        await db.execute(
            select(UserApiKey).where(
                UserApiKey.key_hash == key_hash,
                UserApiKey.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if not key_row:
        raise HTTPException(status_code=401, detail="Invalid or revoked API key.")
    user = (
        await db.execute(
            select(User).where(User.id == key_row.user_id, User.is_active.is_(True))
        )
    ).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=401, detail="API key owner is inactive.")
    return user


async def dispatch_mcp_rpc(
    db: AsyncSession, user: User, payload: Dict[str, Any]
) -> Dict[str, Any]:
    rpc_id = payload.get("id")
    method = payload.get("method")
    params = payload.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": rpc_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "serverInfo": {"name": "ai-native-journal-mcp", "version": "0.1.0"},
                "capabilities": {"tools": {}},
            },
        }

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rpc_id, "result": {"tools": MCP_READ_ONLY_TOOLS}}

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        ctx = ToolContext(db=db, user=user, agent_name="mcp_server")
        if name == "search_content":
            res = await search_articles(
                ctx, query=str(args.get("query", "")), limit=int(args.get("limit", 10))
            )
        elif name == "search_knowledge":
            res = await search_knowledge(
                ctx, query=str(args.get("query", "")), limit=int(args.get("limit", 5))
            )
        elif name == "search_media":
            res = await search_media(
                ctx, query=str(args.get("query", "")), limit=int(args.get("limit", 10))
            )
        elif name == "get_article":
            res = await get_article(ctx, content_id=str(args.get("content_id", "")))
        else:
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "error": {
                    "code": -32601,
                    "message": f"Tool '{name}' is not exposed (read-only MCP server).",
                },
            }
        return {
            "jsonrpc": "2.0",
            "id": rpc_id,
            "result": {"content": [{"type": "text", "text": json.dumps(res)}]},
        }

    return {
        "jsonrpc": "2.0",
        "id": rpc_id,
        "error": {"code": -32601, "message": f"Unknown method '{method}'"},
    }


mcp_router = APIRouter(prefix="/mcp", tags=["mcp"])


@mcp_router.post("")
async def mcp_http_endpoint(
    request: Request,
    authorization: Optional[str] = Header(default=None),
    x_api_key: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
):
    user = await authenticate_api_key(db, authorization or x_api_key)
    body = await request.json()
    return await dispatch_mcp_rpc(db, user, body)


async def _run_stdio(api_key: Optional[str]) -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        payload = json.loads(line)
        async with async_session_factory() as db:
            try:
                user = await authenticate_api_key(db, api_key)
                resp = await dispatch_mcp_rpc(db, user, payload)
            except HTTPException as exc:
                resp = {
                    "jsonrpc": "2.0",
                    "id": payload.get("id"),
                    "error": {"code": -32001, "message": exc.detail},
                }
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AI-Native Journal Read-Only MCP Server")
    parser.add_argument("--stdio", action="store_true", help="Run over stdio")
    args = parser.parse_args()
    if args.stdio:
        asyncio.run(_run_stdio(os.environ.get("AICMS_API_KEY")))

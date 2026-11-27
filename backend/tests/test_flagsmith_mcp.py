"""Unit tests for Official Flagsmith MCP Server client, allowlists, schemas, and policy gates."""

from __future__ import annotations

import json

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.integrations.flagsmith_mcp import (
    FlagsmithMCPError,
    FlagsmithMCPManager,
)
from app.models import AuditLog
from app.services.policy_engine import PolicyViolationError


def _make_mcp_transport(
    *,
    auth_fail: bool = False,
    timeout: bool = False,
    disconnect: bool = False,
) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        if timeout:
            raise httpx.ReadTimeout("MCP read timeout", request=request)
        if disconnect:
            raise httpx.ConnectError("MCP server disconnected", request=request)
        if auth_fail:
            return httpx.Response(401, json={"error": "Unauthorized"})

        body = json.loads(request.content.decode("utf-8"))
        method = body.get("method")
        if method == "initialize":
            return httpx.Response(
                200,
                headers={"mcp-session-id": "sess-123", "content-type": "text/event-stream"},
                text='event: message\ndata: {"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-03-26","serverInfo":{"name":"Flagsmith","version":"3.4.11"}}}\n\n',
            )
        if method == "notifications/initialized":
            return httpx.Response(202, text="")
        if method == "tools/list":
            tools = [
                {
                    "name": "list_project_features",
                    "description": "List features",
                    "inputSchema": {
                        "type": "object",
                        "properties": {"project_pk": {"type": "integer"}},
                        "required": ["project_pk"],
                    },
                },
                {
                    "name": "create_feature",
                    "description": "Create feature",
                    "inputSchema": {
                        "type": "object",
                        "properties": {"project_pk": {"type": "integer"}, "name": {"type": "string"}},
                        "required": ["project_pk", "name"],
                    },
                },
            ]
            return httpx.Response(
                200,
                headers={"content-type": "text/event-stream"},
                text=f'event: message\ndata: {json.dumps({"jsonrpc":"2.0","id":2,"result":{"tools":tools}})}\n\n',
            )
        if method == "tools/call":
            params = body.get("params") or {}
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json={"jsonrpc": "2.0", "id": 3, "result": {"content": [{"type": "text", "text": json.dumps(params)}]}},
            )
        return httpx.Response(400, json={"error": "Unknown method"})

    return httpx.MockTransport(handler)


@pytest.mark.asyncio
async def test_mcp_discovery_schema_valid_call_and_audit(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    mgr = FlagsmithMCPManager(
        mcp_url="https://mcp.flagsmith.com",
        org_token="tok-test",
        transport=_make_mcp_transport(),
    )
    compact = await mgr.discover_tools(include_schemas=False)
    assert len(compact) == 2
    assert "inputSchema" not in compact[0]  # Progressive discovery omits bulky schemas

    schema = await mgr.get_tool_schema("list_project_features")
    assert "project_pk" in schema["properties"]

    async with session_factory() as session:
        res = await mgr.call_tool(
            session,
            agent_name="flag_agent",
            tool_name="list_project_features",
            arguments={"project_pk": 56055},
            actor_id="op-1",
        )
        assert res["tool_name"] == "list_project_features"
        assert res["mutating"] is False

        audits = (await session.execute(select(AuditLog))).scalars().all()
        assert any(a.event_action == "flagsmith.mcp_tool_called" for a in audits)


@pytest.mark.asyncio
async def test_mcp_allowlist_schema_and_mutation_approval_enforcement(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    mgr = FlagsmithMCPManager(
        mcp_url="https://mcp.flagsmith.com",
        org_token="tok-test",
        transport=_make_mcp_transport(),
    )
    async with session_factory() as session:
        # Disallowed tool for identity_explainer
        with pytest.raises(PolicyViolationError, match="not allowlisted"):
            await mgr.call_tool(
                session,
                agent_name="identity_explainer",
                tool_name="create_feature",
                arguments={"project_pk": 56055, "name": "x"},
            )

        # Invalid schema (missing required project_pk)
        with pytest.raises(FlagsmithMCPError, match="Missing required MCP argument"):
            await mgr.call_tool(
                session,
                agent_name="flag_agent",
                tool_name="list_project_features",
                arguments={},
            )

        # Mutating tool without approval_verified=True blocked by PolicyEngine
        with pytest.raises(PolicyViolationError, match="requires verified human approval"):
            await mgr.call_tool(
                session,
                agent_name="flag_agent",
                tool_name="create_feature",
                arguments={"project_pk": 56055, "name": "new_flag"},
                environment_name="production",
                approval_verified=False,
            )


@pytest.mark.asyncio
async def test_mcp_auth_timeout_and_disconnection() -> None:
    mgr_auth = FlagsmithMCPManager(
        mcp_url="https://mcp.flagsmith.com",
        org_token="bad",
        transport=_make_mcp_transport(auth_fail=True),
    )
    with pytest.raises(FlagsmithMCPError, match="authentication failed"):
        await mgr_auth.connect()

    mgr_to = FlagsmithMCPManager(
        mcp_url="https://mcp.flagsmith.com",
        org_token="tok",
        transport=_make_mcp_transport(timeout=True),
        max_retries=0,
    )
    with pytest.raises(FlagsmithMCPError, match="connection error"):
        await mgr_to.connect()

    mgr_dc = FlagsmithMCPManager(
        mcp_url="https://mcp.flagsmith.com",
        org_token="tok",
        transport=_make_mcp_transport(disconnect=True),
        max_retries=0,
    )
    with pytest.raises(FlagsmithMCPError, match="connection error"):
        await mgr_dc.connect()

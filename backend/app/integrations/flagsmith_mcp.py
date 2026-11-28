"""Official Flagsmith MCP Server client, dynamic tool registry, allowlists, and policy-gated invocation."""

from __future__ import annotations

import json
import time
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import redact_dict, scrub_secrets
from app.integrations.flagsmith_cli import resolve_flagsmith_profile
from app.models import ActorType, AuditStatus, PolicyCategory
from app.services.policy_engine import PolicyEngine, PolicyViolationError

# Explicit per-agent MCP tool allowlists (discovered tool names from https://mcp.flagsmith.com)
MCP_AGENT_ALLOWLISTS: dict[str, frozenset[str]] = {
    "pr_agent": frozenset(
        {
            "list_project_features",
            "get_feature_flag",
            "list_project_environments",
        }
    ),
    "flag_agent": frozenset(
        {
            "list_project_features",
            "get_feature_flag",
            "list_project_environments",
            "list_environments",
            "get_environment_feature_versions",
            "create_feature",
            "update_feature",
            "update_environment_feature_state",
            "create_environment_feature_version",
            "create_segment_override",
        }
    ),
    "experiment_agent": frozenset(
        {
            "list_experiments",
            "get_experiment",
            "get_experiment_results",
            "get_experiment_exposures",
            "list_metrics",
            "get_metric",
            "create_experiment",
            "update_experiment",
        }
    ),
    "identity_explainer": frozenset(
        {
            "list_project_features",
            "get_feature_flag",
            "list_project_segments",
            "get_project_segment",
            "get_feature_evaluation_data",
        }
    ),
    "cleanup_agent": frozenset(
        {
            "list_project_features",
            "get_feature_flag",
            "get_feature_code_references",
            "get_feature_health_events",
            "get_feature_lifecycle_counts",
            "update_feature",
        }
    ),
    "supervisor": frozenset(
        {
            "list_project_environments",
            "list_environments",
            "list_project_features",
            "list_experiments",
        }
    ),
}

MCP_MUTATING_TOOLS: frozenset[str] = frozenset(
    {
        "create_feature",
        "update_feature",
        "update_environment_feature_state",
        "create_environment_feature_version",
        "create_environment_feature_version_state",
        "create_segment_override",
        "create_experiment",
        "update_experiment",
        "create_metric",
        "update_metric",
        "create_project_segment",
        "update_project_segment",
        "create_feature_multivariate_option",
        "update_feature_multivariate_option",
        "delete_feature_multivariate_option",
        "add_feature_to_release_pipeline",
        "create_environment_feature_change_request",
    }
)


class FlagsmithMCPError(Exception):
    """Raised when Flagsmith MCP connection, discovery, validation, or invocation fails."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(scrub_secrets(message))
        self.message = scrub_secrets(message)
        self.status_code = status_code


def _parse_mcp_jsonrpc_response(resp: httpx.Response) -> dict[str, Any]:
    ct = (resp.headers.get("content-type") or "").lower()
    if "text/event-stream" in ct or "data: " in resp.text:
        for line in resp.text.splitlines():
            if line.startswith("data: "):
                raw = line[6:].strip()
                if raw:
                    return dict(json.loads(raw))
        raise FlagsmithMCPError("Empty SSE stream from Flagsmith MCP server.")
    return dict(resp.json())


def validate_tool_arguments(schema: dict[str, Any], arguments: dict[str, Any]) -> None:
    """Validate arguments against a discovered JSON Schema."""
    if not isinstance(arguments, dict):
        raise FlagsmithMCPError("MCP tool arguments must be a JSON object.")
    required = schema.get("required") or []
    for req_key in required:
        if req_key not in arguments or arguments[req_key] is None:
            raise FlagsmithMCPError(f"Missing required MCP argument '{req_key}'.")
    props = schema.get("properties") or {}
    if props:
        unknown = [k for k in arguments if k not in props]
        if unknown:
            raise FlagsmithMCPError(f"Unknown MCP arguments not in schema: {', '.join(unknown)}")


class FlagsmithMCPManager:
    """Manages Streamable HTTP lifecycle, dynamic tool registry, and policy-gated MCP calls."""

    def __init__(
        self,
        *,
        mcp_url: str | None = None,
        org_token: str | None = None,
        timeout_seconds: int | None = None,
        max_retries: int = 1,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        cfg = get_settings()
        profile = resolve_flagsmith_profile(cfg)
        self.enabled = bool(cfg.FLAGSMITH_MCP_ENABLED)
        self.deployment_mode = profile["deployment_mode"]
        self.mcp_url = (mcp_url if mcp_url is not None else profile["mcp_url"]).strip()
        self.org_token = org_token if org_token is not None else profile["org_token"]
        self.timeout_seconds = float(timeout_seconds or cfg.FLAGSMITH_MCP_TIMEOUT_SECONDS)
        self.max_retries = max_retries
        self._transport = transport
        self._session_id: str | None = None
        self._server_info: dict[str, Any] = {}
        self._tools_by_name: dict[str, dict[str, Any]] = {}
        self._tools_cached_at: float = 0.0
        self._cache_ttl: float = 300.0

    def _headers(self, *, session_id: str | None = None) -> dict[str, str]:
        h = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self.org_token:
            h["Authorization"] = f"Api-Key {self.org_token}"
        if session_id:
            h["Mcp-Session-Id"] = session_id
        return h

    async def _post_rpc(
        self,
        client: httpx.AsyncClient,
        payload: dict[str, Any],
        *,
        session_id: str | None = None,
    ) -> httpx.Response:
        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                resp = await client.post(
                    self.mcp_url,
                    headers=self._headers(session_id=session_id),
                    json=payload,
                )
                if resp.status_code in (401, 403):
                    raise FlagsmithMCPError(
                        f"Flagsmith MCP authentication failed (HTTP {resp.status_code}).",
                        status_code=resp.status_code,
                    )
                if resp.status_code >= 500 and attempt < self.max_retries:
                    continue
                if resp.status_code >= 400:
                    raise FlagsmithMCPError(
                        f"Flagsmith MCP HTTP {resp.status_code}: {resp.text[:200]}",
                        status_code=resp.status_code,
                    )
                return resp
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                last_exc = exc
                if attempt >= self.max_retries:
                    raise FlagsmithMCPError(f"Flagsmith MCP connection error: {exc}") from exc
        raise FlagsmithMCPError(f"Flagsmith MCP connection failed: {last_exc}")

    async def connect(self, *, force: bool = False) -> dict[str, Any]:
        if not self.enabled:
            raise FlagsmithMCPError("Flagsmith MCP integration is disabled (FLAGSMITH_MCP_ENABLED=false).")
        if not self.mcp_url:
            raise FlagsmithMCPError("Flagsmith MCP endpoint URL is not configured.")
        if not self.org_token:
            raise FlagsmithMCPError("Flagsmith MCP credentials (FLAGSMITH_ORG_TOKEN) are not configured.")
        if self._session_id and not force:
            return {"session_id": self._session_id, "server_info": self._server_info}

        async with httpx.AsyncClient(timeout=self.timeout_seconds, transport=self._transport) as client:
            init_resp = await self._post_rpc(
                client,
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-03-26",
                        "capabilities": {},
                        "clientInfo": {"name": "releaseguard-ai", "version": "1.0.0"},
                    },
                },
            )
            sid = init_resp.headers.get("mcp-session-id")
            parsed = _parse_mcp_jsonrpc_response(init_resp)
            if "error" in parsed:
                raise FlagsmithMCPError(f"MCP initialize error: {parsed['error']}")
            self._session_id = sid
            self._server_info = (parsed.get("result") or {}).get("serverInfo") or {}

            await self._post_rpc(
                client,
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                session_id=sid,
            )
            return {"session_id": sid, "server_info": self._server_info}

    async def discover_tools(
        self,
        *,
        force_refresh: bool = False,
        include_schemas: bool = False,
    ) -> list[dict[str, Any]]:
        now = time.monotonic()
        if not force_refresh and self._tools_by_name and (now - self._tools_cached_at) < self._cache_ttl:
            tools = list(self._tools_by_name.values())
        else:
            conn = await self.connect(force=force_refresh)
            sid = conn.get("session_id")
            async with httpx.AsyncClient(timeout=self.timeout_seconds, transport=self._transport) as client:
                resp = await self._post_rpc(
                    client,
                    {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
                    session_id=sid,
                )
                parsed = _parse_mcp_jsonrpc_response(resp)
                if "error" in parsed:
                    raise FlagsmithMCPError(f"MCP tools/list error: {parsed['error']}")
                tools = list((parsed.get("result") or {}).get("tools") or [])
                self._tools_by_name = {
                    str(t["name"]): t for t in tools if isinstance(t, dict) and t.get("name")
                }
                self._tools_cached_at = now

        if include_schemas:
            return tools
        # Progressive discovery: return compact metadata without full schemas unless requested
        return [
            {
                "name": t.get("name"),
                "description": (t.get("description") or "")[:200],
                "mutating": t.get("name") in MCP_MUTATING_TOOLS,
            }
            for t in tools
        ]

    async def get_tool_schema(self, tool_name: str) -> dict[str, Any]:
        if tool_name not in self._tools_by_name:
            await self.discover_tools(force_refresh=True, include_schemas=True)
        tool = self._tools_by_name.get(tool_name)
        if not tool:
            raise FlagsmithMCPError(f"MCP tool '{tool_name}' not found on connected server.")
        return dict(tool.get("inputSchema") or {})

    async def call_tool(
        self,
        session: AsyncSession,
        *,
        agent_name: str,
        tool_name: str,
        arguments: dict[str, Any],
        environment_name: str | None = None,
        actor_id: str | None = None,
        approval_verified: bool = False,
    ) -> dict[str, Any]:
        allowlist = MCP_AGENT_ALLOWLISTS.get(agent_name)
        if allowlist is None or tool_name not in allowlist:
            await PolicyEngine.record_audit_log(
                session,
                actor_type=ActorType.AGENT,
                actor_id=actor_id,
                policy_category=PolicyCategory.DENY,
                event_action="flagsmith.mcp_tool_denied",
                resource_type="mcp_tool",
                resource_id=tool_name,
                environment_name=environment_name,
                status=AuditStatus.BLOCKED,
                details={"agent_name": agent_name, "reason": "not_in_allowlist"},
            )
            raise PolicyViolationError(
                f"MCP tool '{tool_name}' is not allowlisted for agent '{agent_name}'."
            )

        schema = await self.get_tool_schema(tool_name)
        validate_tool_arguments(schema, arguments)

        is_mutating = tool_name in MCP_MUTATING_TOOLS
        policy_cat = PolicyCategory.A
        if is_mutating:
            await PolicyEngine.assert_agent_governance_allows_mutation(
                session,
                action_type=f"mcp.{tool_name}",
                actor_id=actor_id,
                resource_type="mcp_tool",
                resource_id=tool_name,
                environment_name=environment_name,
            )
            action_key = (
                "flagsmith.toggle_flag"
                if "feature_state" in tool_name or "version" in tool_name
                else "flagsmith.create_flag"
            )
            policy_cat, requires_approval = await PolicyEngine.evaluate_action(
                session,
                action_type=action_key,
                environment_name=environment_name,
                actor_type=ActorType.AGENT,
                actor_id=actor_id,
                resource_type="mcp_tool",
                resource_id=tool_name,
            )
            if (requires_approval or not environment_name) and not approval_verified:
                raise PolicyViolationError(
                    f"Mutating MCP tool '{tool_name}' requires verified human approval (Category {policy_cat.value})."
                )

        conn = await self.connect()
        sid = conn.get("session_id")
        async with httpx.AsyncClient(timeout=self.timeout_seconds, transport=self._transport) as client:
            resp = await self._post_rpc(
                client,
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {"name": tool_name, "arguments": arguments},
                },
                session_id=sid,
            )
            parsed = _parse_mcp_jsonrpc_response(resp)
            if "error" in parsed:
                await PolicyEngine.record_audit_log(
                    session,
                    actor_type=ActorType.AGENT,
                    actor_id=actor_id,
                    policy_category=policy_cat,
                    event_action="flagsmith.mcp_tool_failed",
                    resource_type="mcp_tool",
                    resource_id=tool_name,
                    environment_name=environment_name,
                    status=AuditStatus.FAILED,
                    details={"agent_name": agent_name, "error": str(parsed["error"])},
                )
                raise FlagsmithMCPError(f"MCP tool '{tool_name}' error: {parsed['error']}")

        result = parsed.get("result") or {}
        await PolicyEngine.record_audit_log(
            session,
            actor_type=ActorType.AGENT,
            actor_id=actor_id,
            policy_category=policy_cat,
            event_action="flagsmith.mcp_tool_called",
            resource_type="mcp_tool",
            resource_id=tool_name,
            environment_name=environment_name,
            status=AuditStatus.SUCCESS,
            details=redact_dict(
                {
                    "agent_name": agent_name,
                    "mutating": is_mutating,
                    "arguments": arguments,
                }
            ),
        )
        return {
            "tool_name": tool_name,
            "agent_name": agent_name,
            "mutating": is_mutating,
            "result": result,
        }

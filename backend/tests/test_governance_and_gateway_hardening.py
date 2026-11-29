"""Failure-injection & hardening tests for Flagsmith governance, MCP permissions, and Gateway."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from app.integrations.flagsmith_client import FlagsmithAPIError
from app.integrations.flagsmith_gateway import FlagsmithGateway
from app.integrations.flagsmith_mcp import FlagsmithMCPError, FlagsmithMCPManager
from app.models import AuditLog, AuditStatus
from app.services.agent_governance import (
    clear_governance_cache,
    get_agent_governance_state,
)
from app.services.policy_engine import (
    AgentHaltedError,
    PolicyEngine,
    PolicyViolationError,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


class _GovernanceFakeClient:
    def __init__(self, *, enabled: bool = True, fail: bool = False) -> None:
        self.enabled = enabled
        self.fail = fail
        self.calls = 0

    async def evaluate_identity_detailed(self, env_key: str, *, identifier: str, traits=None):
        self.calls += 1
        if self.fail:
            raise FlagsmithAPIError("Flagsmith unreachable")
        return {
            "identifier": identifier,
            "flags": {
                "releaseguard_agent_enabled": {"enabled": self.enabled, "feature_id": 999},
                "category_b_requires_confirmation": {"enabled": True},
            },
        }


@pytest.mark.asyncio
async def test_governance_fail_closed_and_immediate_kill_switch_recheck(
    session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.core.config import get_settings

    cfg = get_settings()
    monkeypatch.setattr(cfg, "APP_ENV", "development")
    monkeypatch.setattr(cfg, "FLAGSMITH_AGENT_GOVERNANCE_DISABLED", False)
    monkeypatch.setattr(cfg, "FLAGSMITH_DEV_ENV_KEY", "dev_key_test")
    clear_governance_cache()

    # 1. Unreachable Flagsmith -> fail-closed
    bad_client = _GovernanceFakeClient(fail=True)
    state = await get_agent_governance_state(flagsmith_client=bad_client, force_refresh=True)  # type: ignore[arg-type]
    assert state.halted is True
    assert state.governance_mode == "agent_halted"

    # 2. Enabled initially (cached), then disabled mid-workflow -> protected mutation force-refreshes and blocks
    live_client = _GovernanceFakeClient(enabled=True)
    ok_state = await get_agent_governance_state(flagsmith_client=live_client, force_refresh=True)  # type: ignore[arg-type]
    assert ok_state.halted is False

    live_client.enabled = False
    async with session_factory() as session:
        with pytest.raises(AgentHaltedError, match="kill switch"):
            await PolicyEngine.assert_agent_governance_allows_mutation(
                session,
                action_type="flagsmith.toggle_flag",
                actor_id="op-1",
                environment_name="development",
                flagsmith_client=live_client,
            )

        # 3. Re-enabled -> resumes
        live_client.enabled = True
        await PolicyEngine.assert_agent_governance_allows_mutation(
            session,
            action_type="flagsmith.toggle_flag",
            actor_id="op-1",
            environment_name="development",
            flagsmith_client=live_client,
        )
    clear_governance_cache()


@pytest.mark.asyncio
async def test_mcp_permission_matrix_and_unknown_env_fail_closed(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    mgr = FlagsmithMCPManager(mcp_url="https://mcp.flagsmith.com", org_token="ser.fake")
    mgr.enabled = True
    mgr._tools_by_name = {
        "update_environment_feature_state": {
            "name": "update_environment_feature_state",
            "inputSchema": {"type": "object", "required": ["environment_api_key", "feature", "enabled"]},
        },
        "list_project_features": {
            "name": "list_project_features",
            "inputSchema": {"type": "object", "required": ["project_pk"]},
        },
    }
    mgr._tools_cached_at = 9999999999.0

    async with session_factory() as session:
        # pr_agent cannot call mutating tool
        with pytest.raises(PolicyViolationError, match="not allowlisted"):
            await mgr.call_tool(
                session,
                agent_name="pr_agent",
                tool_name="update_environment_feature_state",
                arguments={"environment_api_key": "k", "feature": 1, "enabled": True},
                environment_name="development",
                actor_id="op-1",
                approval_verified=True,
            )

        # flag_agent mutating without environment_name and without approval_verified -> blocked
        with pytest.raises(PolicyViolationError, match="requires verified human approval"):
            await mgr.call_tool(
                session,
                agent_name="flag_agent",
                tool_name="update_environment_feature_state",
                arguments={"environment_api_key": "k", "feature": 1, "enabled": True},
                environment_name=None,
                actor_id="op-1",
                approval_verified=False,
            )


@pytest.mark.asyncio
async def test_gateway_readback_mismatch_records_failed_audit_and_error(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    FlagsmithGateway.clear_idempotency_cache()

    class _MismatchRest:
        async def get_flag_state(self, env_key: str, feature_id: int):
            return {"enabled": False}

        async def toggle_flag(self, *, env_key: str, feature_id: int, enabled: bool):
            return {"enabled": enabled}

        async def verify_live_state(self, **kwargs):
            return {"matches": False, "mismatches": ["enabled mismatch: expected True, got False"]}

    gw = FlagsmithGateway(rest_client=_MismatchRest())  # type: ignore[arg-type]
    async with session_factory() as session:
        res = await gw.execute_mutation(
            session,
            idempotency_key="idem-mismatch-1",
            action_type="flagsmith.toggle_flag",
            environment_name="development",
            env_key="dev_key",
            project_id=56055,
            feature_id=304846,
            flag_key="new_payment_flow",
            enabled=True,
            actor_id="op-1",
            approval_verified=True,
        )
        assert res["verified"] is False
        assert res["error"] == ["enabled mismatch: expected True, got False"]
        assert res["operation"] == "flagsmith.toggle_flag"
        assert res["strategy"] == "rest"
        assert res["timestamp"]

        row = (
            await session.execute(
                select(AuditLog).where(AuditLog.event_action == "flagsmith.gateway_mutation").limit(1)
            )
        ).scalar_one()
        assert row.status == AuditStatus.FAILED
    FlagsmithGateway.clear_idempotency_cache()


@pytest.mark.asyncio
async def test_mcp_disconnect_raises_clean_error() -> None:
    mgr = FlagsmithMCPManager(mcp_url="https://mcp.flagsmith.com", org_token="ser.fake")
    mgr.enabled = True
    mgr.connect = AsyncMock(side_effect=FlagsmithMCPError("Connection refused"))  # type: ignore[method-assign]
    with pytest.raises(FlagsmithMCPError, match="Connection refused"):
        await mgr.discover_tools(force_refresh=True)

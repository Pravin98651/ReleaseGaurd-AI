"""Security & deduplication tests for Unified FlagsmithGateway."""

from __future__ import annotations

import pytest
from app.integrations.flagsmith_gateway import FlagsmithGateway
from app.services.policy_engine import PolicyViolationError, PreconditionDriftError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


class _FakeRestClient:
    def __init__(self, current_enabled: bool = False) -> None:
        self.current_enabled = current_enabled
        self.toggle_calls = 0

    async def get_flag_state(self, env_key: str, feature_id: int):
        return {"enabled": self.current_enabled}

    async def toggle_flag(self, *, env_key: str, feature_id: int, enabled: bool):
        self.toggle_calls += 1
        self.current_enabled = enabled
        return {"enabled": enabled}

    async def verify_live_state(self, **kwargs):
        return {"matches": True, "enabled": self.current_enabled}


@pytest.mark.asyncio
async def test_gateway_prevents_duplicate_mutation_and_enforces_prod_approval(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    FlagsmithGateway.clear_idempotency_cache()
    rest = _FakeRestClient(current_enabled=False)
    gw = FlagsmithGateway(rest_client=rest)  # type: ignore[arg-type]

    async with session_factory() as session:
        # Production without approval_verified=True is blocked
        with pytest.raises(PolicyViolationError, match="requires human approval"):
            await gw.execute_mutation(
                session,
                idempotency_key="idem-prod-1",
                action_type="flagsmith.toggle_flag",
                environment_name="production",
                env_key="prod_key",
                project_id=56055,
                feature_id=304846,
                flag_key="new_payment_flow",
                enabled=True,
                actor_id="op-1",
                approval_verified=False,
            )

        # Drift check blocks if live state != expected_enabled
        with pytest.raises(PreconditionDriftError, match="Drift detected"):
            await gw.execute_mutation(
                session,
                idempotency_key="idem-drift-1",
                action_type="flagsmith.toggle_flag",
                environment_name="development",
                env_key="dev_key",
                project_id=56055,
                feature_id=304846,
                flag_key="new_payment_flow",
                enabled=True,
                actor_id="op-1",
                approval_verified=True,
                expected_enabled=True,  # actual is False!
            )

        # Valid mutation executes once; retry with same idempotency_key is deduplicated
        r1 = await gw.execute_mutation(
            session,
            idempotency_key="idem-dev-1",
            action_type="flagsmith.toggle_flag",
            environment_name="development",
            env_key="dev_key",
            project_id=56055,
            feature_id=304846,
            flag_key="new_payment_flow",
            enabled=True,
            actor_id="op-1",
            approval_verified=True,
            expected_enabled=False,
        )
        assert r1["executed"] is True
        assert r1["deduplicated"] is False
        assert rest.toggle_calls == 1

        r2 = await gw.execute_mutation(
            session,
            idempotency_key="idem-dev-1",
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
        assert r2["deduplicated"] is True
        assert rest.toggle_calls == 1
    FlagsmithGateway.clear_idempotency_cache()


@pytest.mark.asyncio
async def test_operational_workflows_wire_cli_and_mcp_via_gateway(
    session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from unittest.mock import AsyncMock, MagicMock

    from app.agents.tools.context import ToolExecutionContext
    from app.agents.tools.flag_tools import handle_flagsmith_list_flags
    from app.schemas.tools import FlagsmithListFlagsInput
    from app.services.flagsmith_service import FlagsmithGovernanceService

    rest = _FakeRestClient(current_enabled=True)
    async with session_factory() as session:
        ctx = ToolExecutionContext(session=session, flagsmith_client=rest)  # type: ignore[arg-type]
        gw = await ctx.get_flagsmith_gateway()
        assert isinstance(gw, FlagsmithGateway)
        assert gw.rest is rest

        # 1. Agent tool list_flags with strategy="cli" and strategy="mcp"
        fake_gw = MagicMock()
        fake_gw.list_flags = AsyncMock(
            side_effect=[
                {"strategy": "cli", "items": [{"name": "checkout_v2"}]},
                {
                    "strategy": "mcp",
                    "result": {"content": [{"type": "text", "text": '[{"name": "checkout_v2"}]'}]},
                },
            ]
        )
        monkeypatch.setattr(ctx, "get_flagsmith_gateway", AsyncMock(return_value=fake_gw))
        synced_flag = MagicMock(
            id="00000000-0000-0000-0000-000000000001",
            flagsmith_feature_id=123,
            key="checkout_v2",
            is_archived=False,
            env_states={"development": {"enabled": True}},
        )
        synced_flag.flag_type.value = "STANDARD"
        monkeypatch.setattr(ctx, "sync_flag_from_flagsmith", AsyncMock(return_value=synced_flag))

        cli_out = await handle_flagsmith_list_flags(
            ctx, FlagsmithListFlagsInput(project_id=56055, strategy="cli")
        )
        assert len(cli_out["flags"]) == 1
        assert cli_out["flags"][0]["key"] == "checkout_v2"

        mcp_out = await handle_flagsmith_list_flags(
            ctx, FlagsmithListFlagsInput(project_id=56055, strategy="mcp")
        )
        assert len(mcp_out["flags"]) == 1
        assert fake_gw.list_flags.await_count == 2

        # 2. FlagsmithGovernanceService.explain_identity with transport="cli"
        fake_gw.evaluate_identity = AsyncMock(
            return_value={
                "strategy": "cli",
                "evaluation": {"flags": {"checkout_v2": {"enabled": True, "value": "v2"}}},
            }
        )
        monkeypatch.setattr(ctx, "resolve_env_key", AsyncMock(return_value="dev_key_123"))
        explained = await FlagsmithGovernanceService.explain_identity(
            ctx,
            environment_name="development",
            identifier="user_42",
            traits={"plan": "pro"},
            transport="cli",
        )
        assert explained["flag_explanations"][0]["evaluation_source"] == "OBSERVED_CLI_V2"
        assert fake_gw.evaluate_identity.await_count == 2


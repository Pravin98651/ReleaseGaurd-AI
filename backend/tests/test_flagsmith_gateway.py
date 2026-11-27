"""Security & deduplication tests for Unified FlagsmithGateway."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.integrations.flagsmith_gateway import FlagsmithGateway
from app.services.policy_engine import PolicyViolationError, PreconditionDriftError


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

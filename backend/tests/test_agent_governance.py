"""Unit tests for fail-closed Flagsmith agent governance."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.integrations.flagsmith_client import FlagsmithAPIError
from app.models import AuditLog, PolicyCategory
from app.services.agent_governance import (
    clear_governance_cache,
    get_agent_governance_state,
)
from app.services.policy_engine import AgentHaltedError, PolicyEngine
from sqlalchemy import select


class _FakeFlagsmithClient:
    def __init__(self, flags: dict | None = None, *, raise_exc: Exception | None = None):
        self.flags = flags or {}
        self.raise_exc = raise_exc
        self.calls = 0

    async def evaluate_identity_detailed(self, env_key: str, *, identifier: str):
        self.calls += 1
        if self.raise_exc is not None:
            raise self.raise_exc
        return {"flags": self.flags}


@pytest.mark.asyncio
async def test_governance_halted_when_kill_switch_off_and_audits(
    session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("FLAGSMITH_AGENT_GOVERNANCE_DISABLED", "false")
    monkeypatch.setenv("FLAGSMITH_DEV_ENV_KEY", "ser.dev_key")
    get_settings.cache_clear()
    clear_governance_cache()

    fake = _FakeFlagsmithClient(
        {
            "releaseguard_agent_enabled": {"enabled": False, "feature_id": 999},
            "category_b_requires_confirmation": {"enabled": True},
        }
    )
    state = await get_agent_governance_state(flagsmith_client=fake)
    assert state.halted is True
    assert state.agent_enabled is False
    assert state.governance_mode == "agent_halted"

    async with session_factory() as session:
        with pytest.raises(AgentHaltedError):
            await PolicyEngine.assert_agent_governance_allows_mutation(
                session,
                action_type="flagsmith.toggle_flag",
                actor_id="op-1",
                resource_type="feature_flag",
                resource_id="flag-1",
                environment_name="development",
                flagsmith_client=fake,
            )
        rows = list((await session.execute(select(AuditLog))).scalars().all())
        assert any(r.event_action == "agent_governance.mutation_blocked" for r in rows)

    get_settings.cache_clear()
    clear_governance_cache()


@pytest.mark.asyncio
async def test_governance_fail_closed_on_flagsmith_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("FLAGSMITH_AGENT_GOVERNANCE_DISABLED", "false")
    monkeypatch.setenv("FLAGSMITH_DEV_ENV_KEY", "ser.dev_key")
    get_settings.cache_clear()
    clear_governance_cache()

    fake = _FakeFlagsmithClient(raise_exc=FlagsmithAPIError(504, "Flagsmith timeout"))
    state = await get_agent_governance_state(flagsmith_client=fake)
    assert state.halted is True
    assert state.source == "fail_closed_error"

    get_settings.cache_clear()
    clear_governance_cache()


@pytest.mark.asyncio
async def test_governance_cache_ttl_and_tighten_only(
    session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("FLAGSMITH_AGENT_GOVERNANCE_DISABLED", "false")
    monkeypatch.setenv("FLAGSMITH_DEV_ENV_KEY", "ser.dev_key")
    monkeypatch.setenv("CATEGORY_B_REQUIRES_CONFIRMATION", "true")
    monkeypatch.setenv("FLAGSMITH_GOVERNANCE_CACHE_TTL_SECONDS", "30")
    get_settings.cache_clear()
    clear_governance_cache()

    fake = _FakeFlagsmithClient(
        {
            "releaseguard_agent_enabled": {"enabled": True, "feature_id": 999},
            # Even if Flagsmith says false, env floor CATEGORY_B_REQUIRES_CONFIRMATION=true wins!
            "category_b_requires_confirmation": {"enabled": False},
        }
    )
    s1 = await get_agent_governance_state(flagsmith_client=fake)
    s2 = await get_agent_governance_state(flagsmith_client=fake)
    assert fake.calls == 1  # Served from TTL cache
    assert s1.halted is False
    assert s2.category_b_requires_confirmation is True

    async with session_factory() as session:
        cat_b, req_b = await PolicyEngine.evaluate_action(
            session,
            action_type="flagsmith.toggle_flag",
            environment_name="development",
        )
        assert cat_b == PolicyCategory.B
        assert req_b is True  # Cannot be loosened by Flagsmith

        cat_c, req_c = await PolicyEngine.evaluate_action(
            session,
            action_type="flagsmith.toggle_flag",
            environment_name="production",
        )
        assert cat_c == PolicyCategory.C
        assert req_c is True

    get_settings.cache_clear()
    clear_governance_cache()


def test_governance_bypass_forbidden_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ENCRYPTION_KEY", "ZmFrZS1rZXktZm9yLXByb2QtdGVzdGluZy0xMjM0NTY3ODkwMTI=")
    monkeypatch.setenv("FLAGSMITH_AGENT_GOVERNANCE_DISABLED", "true")
    get_settings.cache_clear()
    with pytest.raises(ValueError, match="FLAGSMITH_AGENT_GOVERNANCE_DISABLED"):
        get_settings()
    get_settings.cache_clear()

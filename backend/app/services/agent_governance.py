"""Fail-closed Flagsmith agent governance with short TTL cache and tighten-only policy."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from app.core.config import get_settings
from app.integrations.flagsmith_cli import resolve_flagsmith_profile
from app.integrations.flagsmith_client import FlagsmithAPIError, FlagsmithClient


@dataclass(frozen=True)
class AgentGovernanceState:
    agent_enabled: bool
    halted: bool
    halted_reason: str | None
    category_b_requires_confirmation: bool
    governance_mode: str  # "active" | "agent_halted" | "disabled_for_test"
    source: str
    checked_at: str
    flag_states: dict[str, Any]
    kill_switch_feature_id: int | None = None
    project_id: int | str | None = None
    environment_key: str | None = None


_CACHE: tuple[float, AgentGovernanceState] | None = None
_GOVERNANCE_LOCK = asyncio.Lock()


def clear_governance_cache() -> None:
    """Reset the in-memory governance TTL cache (used in tests and after flag updates)."""
    global _CACHE
    _CACHE = None


async def get_agent_governance_state(
    *,
    flagsmith_client: FlagsmithClient | None = None,
    force_refresh: bool = False,
) -> AgentGovernanceState:
    """Evaluate Flagsmith governance flags with fail-closed semantics and tighten-only rules."""
    global _CACHE
    cfg = get_settings()
    profile = resolve_flagsmith_profile(cfg)
    now_iso = datetime.now(UTC).isoformat()

    if (
        (cfg.FLAGSMITH_AGENT_GOVERNANCE_DISABLED and cfg.APP_ENV != "production")
        or cfg.APP_ENV == "test"
    ):
        return AgentGovernanceState(
            agent_enabled=True,
            halted=False,
            halted_reason=None,
            category_b_requires_confirmation=bool(cfg.CATEGORY_B_REQUIRES_CONFIRMATION),
            governance_mode="disabled_for_test",
            source="test_bypass",
            checked_at=now_iso,
            flag_states={},
            project_id=profile["project_id"] or None,
            environment_key=profile["dev_env_key"] or None,
        )

    ttl = float(cfg.FLAGSMITH_GOVERNANCE_CACHE_TTL_SECONDS)
    now_mono = time.monotonic()
    if not force_refresh and _CACHE is not None:
        cached_at, cached_state = _CACHE
        if (now_mono - cached_at) < ttl:
            return cached_state

    async with _GOVERNANCE_LOCK:
        now_mono = time.monotonic()
        if not force_refresh and _CACHE is not None:
            cached_at, cached_state = _CACHE
            if (now_mono - cached_at) < ttl:
                return cached_state

        env_key = (profile["dev_env_key"] or "").strip()
        org_token = (profile["org_token"] or "").strip()
        proj_id = (profile["project_id"] or "").strip()

        if not env_key:
            state = AgentGovernanceState(
                agent_enabled=False,
                halted=True,
                halted_reason="Fail-closed: Flagsmith development environment key is not configured.",
                category_b_requires_confirmation=True,
                governance_mode="agent_halted",
                source="fail_closed_config",
                checked_at=now_iso,
                flag_states={"releaseguard_agent_enabled": False},
                project_id=proj_id or None,
                environment_key=None,
            )
            _CACHE = (now_mono, state)
            return state

        client = flagsmith_client or FlagsmithClient(
            org_token=org_token or None,
            api_url=profile["api_url"],
            edge_api_url=profile["edge_api_url"],
            timeout=5.0,
        )

        try:
            eval_res = await client.evaluate_identity_detailed(
                env_key, identifier="releaseguard_governance"
            )
            flags_map = eval_res.get("flags") or {}
            agent_flag = flags_map.get("releaseguard_agent_enabled")
            cat_b_flag = flags_map.get("category_b_requires_confirmation")

            # Fail-closed if releaseguard_agent_enabled is missing or disabled.
            agent_enabled = bool(agent_flag and agent_flag.get("enabled") is True)
            # Tighten-only: Flagsmith can turn Category B confirmation ON, never OFF below env floor.
            flag_cat_b = bool(cat_b_flag and cat_b_flag.get("enabled") is True)
            cat_b_confirm = bool(cfg.CATEGORY_B_REQUIRES_CONFIRMATION) or flag_cat_b

            kill_switch_fid: int | None = None
            if isinstance(agent_flag, dict) and isinstance(agent_flag.get("feature_id"), int):
                kill_switch_fid = agent_flag.get("feature_id")

            halted = not agent_enabled
            halted_reason = (
                "Agent halted by Flagsmith kill switch (releaseguard_agent_enabled=false)."
                if halted
                else None
            )
            state = AgentGovernanceState(
                agent_enabled=agent_enabled,
                halted=halted,
                halted_reason=halted_reason,
                category_b_requires_confirmation=cat_b_confirm,
                governance_mode="agent_halted" if halted else "active",
                source="flagsmith",
                checked_at=now_iso,
                flag_states={
                    "releaseguard_agent_enabled": agent_enabled,
                    "category_b_requires_confirmation": cat_b_confirm,
                },
                kill_switch_feature_id=kill_switch_fid,
                project_id=proj_id or None,
                environment_key=env_key,
            )
        except (FlagsmithAPIError, Exception) as exc:  # noqa: BLE001
            state = AgentGovernanceState(
                agent_enabled=False,
                halted=True,
                halted_reason=f"Fail-closed: Flagsmith unreachable ({exc}).",
                category_b_requires_confirmation=True,
                governance_mode="agent_halted",
                source="fail_closed_error",
                checked_at=now_iso,
                flag_states={"releaseguard_agent_enabled": False},
                project_id=proj_id or None,
                environment_key=env_key,
            )

        _CACHE = (now_mono, state)
        return state

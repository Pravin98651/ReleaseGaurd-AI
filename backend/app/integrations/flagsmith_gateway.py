"""Unified Flagsmith Integration Gateway routing REST API, CLI v2, and Official MCP."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, ClassVar, Literal

from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.flagsmith_cli import (
    FlagsmithCLIAdapter,
    resolve_flagsmith_profile,
)
from app.integrations.flagsmith_client import FlagsmithClient
from app.integrations.flagsmith_mcp import FlagsmithMCPManager
from app.models import ActorType, AuditStatus
from app.services.policy_engine import (
    PolicyEngine,
    PolicyViolationError,
    PreconditionDriftError,
)

TransportStrategy = Literal["rest", "cli", "mcp"]


class FlagsmithGateway:
    """Unified gateway preserving REST as deterministic default while supporting CLI v2 and MCP."""

    _executed_idempotency_keys: ClassVar[dict[str, dict[str, Any]]] = {}
    _MAX_IDEMPOTENCY_KEYS: ClassVar[int] = 512

    def __init__(
        self,
        *,
        rest_client: FlagsmithClient | None = None,
        cli_adapter: FlagsmithCLIAdapter | None = None,
        mcp_manager: FlagsmithMCPManager | None = None,
    ) -> None:
        profile = resolve_flagsmith_profile()
        self.profile = profile
        self.rest = rest_client or FlagsmithClient(
            org_token=profile["org_token"] or None,
            api_url=profile["api_url"],
            edge_api_url=profile["edge_api_url"],
        )
        self.cli = cli_adapter or FlagsmithCLIAdapter(
            api_url=profile["cli_api_url"],
            org_token=profile["org_token"] or None,
            project_id=profile["project_id"] or None,
        )
        self.mcp = mcp_manager or FlagsmithMCPManager(
            mcp_url=profile["mcp_url"],
            org_token=profile["org_token"] or None,
        )

    @classmethod
    def clear_idempotency_cache(cls) -> None:
        cls._executed_idempotency_keys.clear()

    async def list_flags(
        self,
        session: AsyncSession,
        *,
        project_id: int | str,
        strategy: TransportStrategy = "rest",
        agent_name: str = "flag_agent",
    ) -> dict[str, Any]:
        # No silent downgrade from CLI/MCP failures
        if strategy == "cli":
            items = self.cli.list_flags(project_id=project_id)
            return {"strategy": "cli", "items": items}
        if strategy == "mcp":
            res = await self.mcp.call_tool(
                session,
                agent_name=agent_name,
                tool_name="list_project_features",
                arguments={"project_pk": int(project_id)},
            )
            return {"strategy": "mcp", "result": res["result"]}
        items = await self.rest.list_flags(int(project_id))
        return {"strategy": "rest", "items": items}

    async def evaluate_identity(
        self,
        *,
        env_key: str,
        identifier: str,
        traits: dict[str, Any] | None = None,
        strategy: TransportStrategy = "rest",
    ) -> dict[str, Any]:
        if strategy == "cli":
            return {
                "strategy": "cli",
                "evaluation": self.cli.evaluate_flags(env_key, identifier=identifier),
            }
        res = await self.rest.evaluate_identity_detailed(
            env_key,
            identifier=identifier,
            traits=traits,
        )
        return {"strategy": "rest", "evaluation": res}

    async def execute_mutation(
        self,
        session: AsyncSession,
        *,
        idempotency_key: str,
        action_type: str,
        environment_name: str,
        env_key: str,
        project_id: int,
        feature_id: int,
        flag_key: str,
        enabled: bool,
        strategy: TransportStrategy = "rest",
        actor_id: str | None = None,
        approval_verified: bool = False,
        expected_enabled: bool | None = None,
        agent_name: str = "flag_agent",
    ) -> dict[str, Any]:
        """7-step governed mutation: auth -> policy -> approval -> drift -> execute -> readback -> audit."""
        if not actor_id:
            raise PolicyViolationError("Authorization required: actor_id is missing.")

        if idempotency_key in self._executed_idempotency_keys:
            return {
                **self._executed_idempotency_keys[idempotency_key],
                "deduplicated": True,
            }

        # 1. Governance + PolicyEngine check
        await PolicyEngine.assert_agent_governance_allows_mutation(
            session,
            action_type=action_type,
            actor_id=actor_id,
            resource_type="feature_flag",
            resource_id=str(feature_id),
            environment_name=environment_name,
            flagsmith_client=self.rest,
        )
        cat, requires_approval = await PolicyEngine.evaluate_action(
            session,
            action_type=action_type,
            environment_name=environment_name,
            actor_type=ActorType.USER,
            actor_id=actor_id,
            resource_type="feature_flag",
            resource_id=str(feature_id),
        )
        if requires_approval and not approval_verified:
            raise PolicyViolationError(
                f"Action '{action_type}' requires human approval (Category {cat.value})."
            )

        # 2. Drift detection against expected precondition
        if expected_enabled is not None:
            current = await self.rest.get_flag_state(env_key, feature_id)
            if bool(current.get("enabled")) != bool(expected_enabled):
                raise PreconditionDriftError(
                    f"Drift detected on '{flag_key}': expected enabled={expected_enabled}, "
                    f"observed enabled={current.get('enabled')}."
                )

        # 3. Execute via requested strategy (never silent fallback on failure)
        if strategy == "mcp":
            exec_res = await self.mcp.call_tool(
                session,
                agent_name=agent_name,
                tool_name="update_environment_feature_state",
                arguments={
                    "environment_api_key": env_key,
                    "feature": feature_id,
                    "enabled": enabled,
                },
                environment_name=environment_name,
                actor_id=actor_id,
                approval_verified=approval_verified,
            )
        elif strategy == "cli":
            raise PolicyViolationError(
                "Mutating operations via CLI are disabled; use REST or approval-verified MCP."
            )
        else:
            exec_res = await self.rest.toggle_flag(
                env_key=env_key,
                feature_id=feature_id,
                enabled=enabled,
            )

        # 4. External state readback verification
        verify = await self.rest.verify_live_state(
            env_key=env_key,
            feature_id=feature_id,
            flag_key=flag_key,
            project_id=project_id,
            expected_enabled=enabled,
            verify_edge=True,
        )

        # 5. Audit logging
        await PolicyEngine.record_audit_log(
            session,
            actor_type=ActorType.USER,
            actor_id=actor_id,
            policy_category=cat,
            event_action="flagsmith.gateway_mutation",
            resource_type="feature_flag",
            resource_id=str(feature_id),
            environment_name=environment_name,
            status=AuditStatus.SUCCESS if verify.get("matches") else AuditStatus.FAILED,
            details={
                "strategy": strategy,
                "flag_key": flag_key,
                "enabled": enabled,
                "verified": verify.get("matches"),
            },
        )

        verified = bool(verify.get("matches"))
        out = {
            "operation": action_type,
            "strategy": strategy,
            "project_id": project_id,
            "environment_name": environment_name,
            "feature_id": feature_id,
            "executed": True,
            "verified": verified,
            "approval_verified": approval_verified,
            "deduplicated": False,
            "error": None if verified else (verify.get("mismatches") or "External state readback mismatch"),
            "timestamp": datetime.now(UTC).isoformat(),
            "execution": exec_res,
            "verification": verify,
        }
        if len(self._executed_idempotency_keys) >= self._MAX_IDEMPOTENCY_KEYS:
            oldest_key = next(iter(self._executed_idempotency_keys))
            self._executed_idempotency_keys.pop(oldest_key, None)
        self._executed_idempotency_keys[idempotency_key] = out
        return out

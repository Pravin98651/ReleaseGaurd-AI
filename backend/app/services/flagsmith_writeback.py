"""Write ReleaseGuard lifecycle tags and delimited status block back to Flagsmith features."""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.flagsmith_client import FlagsmithClient
from app.models import (
    ActorType,
    AuditStatus,
    FeatureFlag,
    FlagLifecycleStatus,
    PolicyCategory,
)
from app.services.policy_engine import PolicyEngine

logger = logging.getLogger("releaseguard.flagsmith_writeback")

MARKER_START = "--- ReleaseGuard ---"
MARKER_END = "--- /ReleaseGuard ---"

LIFECYCLE_TAG_MAP: dict[FlagLifecycleStatus, str] = {
    FlagLifecycleStatus.PROPOSED: "rg:proposed",
    FlagLifecycleStatus.CREATED: "rg:created",
    FlagLifecycleStatus.ACTIVE: "rg:active",
    FlagLifecycleStatus.EXPERIMENTING: "rg:experimenting",
    FlagLifecycleStatus.PROMOTED: "rg:promoted",
    FlagLifecycleStatus.CLEANUP_RECOMMENDED: "rg:cleanup-recommended",
    FlagLifecycleStatus.CLEANUP_PR_CREATED: "rg:cleanup-pr-created",
    FlagLifecycleStatus.CLEANUP_APPROVED: "rg:cleanup-approved",
    FlagLifecycleStatus.CLEANED_UP: "rg:cleaned-up",
}

_BLOCK_RE = re.compile(
    rf"\n*{re.escape(MARKER_START)}.*?{re.escape(MARKER_END)}\n*",
    re.DOTALL,
)


def merge_releaseguard_description_block(
    existing_description: str | None,
    *,
    lifecycle_status: str,
    summary: str,
    pr_url: str | None = None,
    approver_name: str | None = None,
    timestamp: str | None = None,
) -> str:
    """Idempotently replace or append the delimited ReleaseGuard block while preserving human text."""
    ts = timestamp or datetime.now(UTC).isoformat()
    lines = [
        MARKER_START,
        f"lifecycle_status: {lifecycle_status}",
        f"last_decision: {summary.strip()}",
    ]
    if pr_url:
        lines.append(f"draft_pr: {pr_url.strip()}")
    if approver_name:
        # Display name only, never email
        safe_name = approver_name.split("@", 1)[0].strip()
        lines.append(f"approver: {safe_name}")
    lines.append(f"updated_at: {ts}")
    lines.append(MARKER_END)
    block = "\n".join(lines)

    base = (existing_description or "").strip()
    if not base:
        return block

    cleaned = _BLOCK_RE.sub("\n\n", base).strip()
    if not cleaned:
        return block
    return f"{cleaned}\n\n{block}"


async def write_back_lifecycle_to_flagsmith(
    session: AsyncSession,
    client: FlagsmithClient,
    *,
    flag: FeatureFlag,
    lifecycle_status: FlagLifecycleStatus,
    summary: str,
    pr_url: str | None = None,
    approver_name: str | None = None,
    actor_id: str | None = None,
) -> dict[str, Any]:
    """Category B non-prod metadata write-back; never fails the main workflow on error."""
    if not flag.flagsmith_project_id or not flag.flagsmith_feature_id:
        return {
            "ok": False,
            "skipped": True,
            "reason": "Flag is missing flagsmith_project_id or flagsmith_feature_id.",
        }

    # PolicyEngine Category B classification check
    await PolicyEngine.evaluate_action(
        session,
        action_type="flagsmith.writeback_metadata",
        environment_name="development",
        actor_type=ActorType.SYSTEM,
        actor_id=actor_id,
        resource_type="feature_flag",
        resource_id=str(flag.id),
    )

    try:
        project_id = flag.flagsmith_project_id
        feature_id = flag.flagsmith_feature_id

        all_tags = await client.list_tags(project_id)
        managed_tag = await client.ensure_tag(project_id, "rg:managed", color="#6366f1")
        target_label = LIFECYCLE_TAG_MAP.get(lifecycle_status, f"rg:{lifecycle_status.value}")
        lifecycle_tag = await client.ensure_tag(project_id, target_label, color="#10b981")

        # Refresh tag label lookup to preserve non-rg:* tags
        rg_tag_ids = {
            int(t["id"])
            for t in all_tags
            if isinstance(t.get("id"), int)
            and str(t.get("label") or "").startswith("rg:")
        }
        feat = await client.get_feature(project_id, feature_id)
        existing_tag_ids = [
            int(tid) for tid in (feat.get("tags") or []) if isinstance(tid, int) and tid not in rg_tag_ids
        ]
        new_tag_ids = sorted(
            set(existing_tag_ids) | {int(managed_tag["id"]), int(lifecycle_tag["id"])}
        )

        merged_desc = merge_releaseguard_description_block(
            feat.get("description"),
            lifecycle_status=lifecycle_status.value,
            summary=summary,
            pr_url=pr_url,
            approver_name=approver_name,
        )

        updated = await client.update_feature_metadata(
            project_id,
            feature_id,
            description=merged_desc,
            tag_ids=new_tag_ids,
        )
        await PolicyEngine.record_audit_log(
            session,
            actor_type=ActorType.SYSTEM,
            actor_id=actor_id,
            policy_category=PolicyCategory.B,
            event_action="flagsmith.state_writeback",
            resource_type="feature_flag",
            resource_id=str(flag.id),
            environment_name="development",
            status=AuditStatus.SUCCESS,
            details={
                "flag_key": flag.key,
                "lifecycle_status": lifecycle_status.value,
                "tags": [target_label, "rg:managed"],
                "pr_url": pr_url,
            },
        )
        return {
            "ok": True,
            "flag_key": flag.key,
            "lifecycle_status": lifecycle_status.value,
            "tags": updated.get("tags"),
            "description": updated.get("description"),
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("Flagsmith state writeback failed for %s: %s", flag.key, exc)
        await PolicyEngine.record_audit_log(
            session,
            actor_type=ActorType.SYSTEM,
            actor_id=actor_id,
            policy_category=PolicyCategory.B,
            event_action="flagsmith.state_writeback_warning",
            resource_type="feature_flag",
            resource_id=str(flag.id),
            environment_name="development",
            status=AuditStatus.FAILED,
            details={"flag_key": flag.key, "error": str(exc)},
        )
        return {"ok": False, "warning": f"Flagsmith write-back failed: {exc}"}

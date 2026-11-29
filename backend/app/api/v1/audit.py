"""Immutable audit logs query, JSON/CSV export, and rollout history endpoints."""

from __future__ import annotations

import csv
import io
import json
import uuid
from datetime import UTC, datetime, time
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query, Response
from sqlalchemy import func, select

from app.api.deps import AuthenticatedOperator, DBSession
from app.core.config import get_settings
from app.models import (
    AuditLog,
    AuditStatus,
    FeatureFlag,
    PolicyCategory,
    RolloutHistory,
)
from app.schemas import AuditLogOut, PaginatedResponse, RolloutHistoryOut

audit_router = APIRouter(tags=["audit"])


def _parse_date_bound(raw: str | None, *, end_of_day: bool = False) -> datetime | None:
    if not raw or not raw.strip():
        return None
    s = raw.strip()
    if len(s) == 10 and s[4] == "-" and s[7] == "-":
        d = datetime.strptime(s, "%Y-%m-%d").date()
        t = time(23, 59, 59, 999999) if end_of_day else time(0, 0, 0, 0)
        return datetime.combine(d, t, tzinfo=UTC)
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _apply_audit_filters(
    stmt: Any,
    *,
    policy_category: PolicyCategory | None,
    event_action: str | None,
    resource_type: str | None,
    status: AuditStatus | None,
    from_dt: datetime | None,
    to_dt: datetime | None,
) -> Any:
    if policy_category is not None:
        stmt = stmt.where(AuditLog.policy_category == policy_category)
    if event_action:
        stmt = stmt.where(AuditLog.event_action.ilike(f"%{event_action.strip()}%"))
    if resource_type:
        stmt = stmt.where(AuditLog.resource_type == resource_type.strip())
    if status is not None:
        stmt = stmt.where(AuditLog.status == status)
    if from_dt is not None:
        stmt = stmt.where(AuditLog.created_at >= from_dt)
    if to_dt is not None:
        stmt = stmt.where(AuditLog.created_at <= to_dt)
    return stmt


@audit_router.get("/audit-logs", response_model=PaginatedResponse[AuditLogOut])
async def list_audit_logs(
    session: DBSession,
    _: AuthenticatedOperator,
    policy_category: Annotated[PolicyCategory | None, Query()] = None,
    event_action: Annotated[str | None, Query()] = None,
    resource_type: Annotated[str | None, Query()] = None,
    status: Annotated[AuditStatus | None, Query()] = None,
    from_raw: Annotated[str | None, Query(alias="from")] = None,
    to_raw: Annotated[str | None, Query(alias="to")] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PaginatedResponse[AuditLogOut]:
    """Query append-only compliance audit logs with optional filters and pagination."""
    from_dt = _parse_date_bound(from_raw, end_of_day=False)
    to_dt = _parse_date_bound(to_raw, end_of_day=True)

    count_q = _apply_audit_filters(
        select(func.count(AuditLog.id)),
        policy_category=policy_category,
        event_action=event_action,
        resource_type=resource_type,
        status=status,
        from_dt=from_dt,
        to_dt=to_dt,
    )
    data_q = _apply_audit_filters(
        select(AuditLog),
        policy_category=policy_category,
        event_action=event_action,
        resource_type=resource_type,
        status=status,
        from_dt=from_dt,
        to_dt=to_dt,
    )

    total = int((await session.execute(count_q)).scalar_one() or 0)
    rows = (
        (
            await session.execute(
                data_q.order_by(AuditLog.created_at.desc()).limit(limit).offset(offset)
            )
        )
        .scalars()
        .all()
    )
    return PaginatedResponse[AuditLogOut](
        items=[AuditLogOut.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@audit_router.get("/audit-logs/export")
async def export_audit_logs(
    session: DBSession,
    _: AuthenticatedOperator,
    format: Annotated[Literal["json", "csv"], Query()] = "json",
    policy_category: Annotated[PolicyCategory | None, Query()] = None,
    event_action: Annotated[str | None, Query()] = None,
    resource_type: Annotated[str | None, Query()] = None,
    status: Annotated[AuditStatus | None, Query()] = None,
    from_raw: Annotated[str | None, Query(alias="from")] = None,
    to_raw: Annotated[str | None, Query(alias="to")] = None,
) -> Response:
    """Export filtered audit logs as downloadable JSON or CSV."""
    from_dt = _parse_date_bound(from_raw, end_of_day=False)
    to_dt = _parse_date_bound(to_raw, end_of_day=True)
    data_q = _apply_audit_filters(
        select(AuditLog),
        policy_category=policy_category,
        event_action=event_action,
        resource_type=resource_type,
        status=status,
        from_dt=from_dt,
        to_dt=to_dt,
    )
    rows = (
        (await session.execute(data_q.order_by(AuditLog.created_at.desc()).limit(5000)))
        .scalars()
        .all()
    )
    items = [AuditLogOut.model_validate(r).model_dump(mode="json") for r in rows]

    if format == "csv":
        buf = io.StringIO()
        fieldnames = [
            "id",
            "created_at",
            "actor_type",
            "actor_id",
            "policy_category",
            "event_action",
            "resource_type",
            "resource_id",
            "environment_name",
            "approval_id",
            "action_hash",
            "status",
            "details",
        ]
        writer = csv.DictWriter(buf, fieldnames=fieldnames)
        writer.writeheader()
        for row in items:
            csv_row = {}
            for k in fieldnames:
                raw_val = (
                    json.dumps(row.get("details") or {}, ensure_ascii=True)
                    if k == "details"
                    else row.get(k)
                )
                if (
                    isinstance(raw_val, str)
                    and raw_val
                    and raw_val.lstrip(" ")[0:1] in ("=", "+", "-", "@", "\t", "\r")
                    and not (raw_val.startswith("-") and raw_val[1:].replace(".", "", 1).isdigit())
                ):
                    raw_val = f"'{raw_val}"
                csv_row[k] = raw_val
            writer.writerow(csv_row)
        return Response(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={
                "Content-Disposition": 'attachment; filename="releaseguard-audit-logs.csv"'
            },
        )

    return Response(
        content=json.dumps({"items": items, "total": len(items)}, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="releaseguard-audit-logs.json"'},
    )


@audit_router.get("/audit-logs/flagsmith")
async def list_flagsmith_audit_logs(
    _: AuthenticatedOperator,
    flag_id: Annotated[str | None, Query()] = None,
    environment_key: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict[str, Any]:
    """Read-only proxy for Flagsmith audit logs with OBSERVED evidence labeling."""
    from app.integrations.flagsmith_cli import resolve_flagsmith_profile
    from app.integrations.flagsmith_links import build_audit_log_url
    from app.services.flagsmith_audit import fetch_flagsmith_audit_logs

    cfg = get_settings()
    profile = resolve_flagsmith_profile(cfg)
    res = await fetch_flagsmith_audit_logs(
        flag_id=flag_id,
        environment_key=environment_key,
        page=page,
        page_size=page_size,
    )
    res["flagsmith_url"] = build_audit_log_url(
        profile["project_id"] or None,
        ui_base_url=profile["ui_base_url"],
    )
    return res


@audit_router.get("/audit-logs/flagsmith/confirm")
async def confirm_flagsmith_audit_entry(
    _: AuthenticatedOperator,
    feature_id: Annotated[str | None, Query()] = None,
    flag_key: Annotated[str | None, Query()] = None,
    environment_name: Annotated[str | None, Query()] = None,
    around_iso: Annotated[str | None, Query()] = None,
) -> dict[str, Any]:
    """Match an executed ReleaseGuard approval against Flagsmith audit logs."""
    from app.services.flagsmith_audit import (
        fetch_flagsmith_audit_logs,
        find_matching_flagsmith_audit_entry,
    )

    res = await fetch_flagsmith_audit_logs(flag_id=feature_id, page=1, page_size=50)
    if not res.get("available"):
        return {
            "available": False,
            "matched": False,
            "entry": None,
            "message": res.get("error") or "Flagsmith audit log unavailable.",
            "source": "flagsmith",
            "evidence_level": "OBSERVED",
        }
    match = find_matching_flagsmith_audit_entry(
        res.get("items") or [],
        feature_id=feature_id,
        flag_key=flag_key,
        environment_name=environment_name,
        around_iso=around_iso,
    )
    return {
        "available": True,
        "matched": match is not None,
        "entry": match,
        "message": (
            "Matched Flagsmith audit entry."
            if match is not None
            else "No matching Flagsmith audit entry found (Flagsmith Free plan retains 0 audit entries)."
        ),
        "source": "flagsmith",
        "evidence_level": "OBSERVED",
    }


@audit_router.get("/rollout-history")
async def list_rollout_history(
    session: DBSession,
    _: AuthenticatedOperator,
    feature_flag_id: Annotated[uuid.UUID | None, Query()] = None,
    environment_name: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    """List immutable Flagsmith rollout transitions with live verification details."""
    base_q = select(RolloutHistory)
    count_q = select(func.count(RolloutHistory.id))

    if feature_flag_id is not None:
        base_q = base_q.where(RolloutHistory.feature_flag_id == feature_flag_id)
        count_q = count_q.where(RolloutHistory.feature_flag_id == feature_flag_id)
    if environment_name:
        env_norm = environment_name.strip().lower()
        base_q = base_q.where(RolloutHistory.environment_name == env_norm)
        count_q = count_q.where(RolloutHistory.environment_name == env_norm)

    total = int((await session.execute(count_q)).scalar_one() or 0)
    rows = (
        (
            await session.execute(
                base_q.order_by(RolloutHistory.created_at.desc()).limit(limit).offset(offset)
            )
        )
        .scalars()
        .all()
    )

    flag_ids = {r.feature_flag_id for r in rows}
    flag_map: dict[uuid.UUID, str] = {}
    if flag_ids:
        flags = (
            await session.execute(select(FeatureFlag).where(FeatureFlag.id.in_(flag_ids)))
        ).scalars().all()
        flag_map = {f.id: f.key for f in flags}

    items: list[dict[str, Any]] = []
    for r in rows:
        d = RolloutHistoryOut.model_validate(r).model_dump(mode="json")
        d["flag_key"] = flag_map.get(r.feature_flag_id)
        items.append(d)

    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
    }

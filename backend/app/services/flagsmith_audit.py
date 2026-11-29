"""Read-only Flagsmith audit log fetcher, normalizer, and approval-confirmation matcher."""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any

from app.core.config import get_settings
from app.integrations.flagsmith_client import FlagsmithAPIError, FlagsmithClient

_AUDIT_CACHE: dict[tuple[str, str, int, int], tuple[float, dict[str, Any]]] = {}
_CACHE_TTL_SECONDS = 15.0


def clear_flagsmith_audit_cache() -> None:
    _AUDIT_CACHE.clear()


def _parse_iso(raw: str | None) -> datetime | None:
    if not raw or not isinstance(raw, str):
        return None
    try:
        dt = datetime.fromisoformat(raw.strip())
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except ValueError:
        return None


def normalize_flagsmith_audit_entry(raw: dict[str, Any]) -> dict[str, Any]:
    author = raw.get("author") or {}
    if isinstance(author, dict):
        first = str(author.get("first_name") or "").strip()
        last = str(author.get("last_name") or "").strip()
        author_name = f"{first} {last}".strip() or str(author.get("email") or "system").split("@", 1)[0]
    else:
        author_name = str(author or "system")

    env = raw.get("environment") or {}
    env_name = env.get("name") if isinstance(env, dict) else (str(env) if env else None)

    return {
        "id": raw.get("id"),
        "created_date": raw.get("created_date"),
        "log": str(raw.get("log") or ""),
        "author_name": author_name,
        "environment_name": env_name,
        "related_object_type": raw.get("related_object_type"),
        "related_object_id": raw.get("related_object_id"),
        "source": "flagsmith",
        "evidence_level": "OBSERVED",
    }


async def fetch_flagsmith_audit_logs(
    *,
    client: FlagsmithClient | None = None,
    project_id: int | str | None = None,
    environment_key: str | None = None,
    flag_id: int | str | None = None,
    page: int = 1,
    page_size: int = 20,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Fetch and normalize Flagsmith audit entries with brief caching and graceful errors."""
    from app.integrations.flagsmith_cli import resolve_flagsmith_profile

    cfg = get_settings()
    profile = resolve_flagsmith_profile(cfg)
    pid = str(project_id or profile["project_id"] or "").strip()
    env_k = str(environment_key or "").strip()
    cache_key = (pid, env_k, page, page_size)

    now_mono = time.monotonic()
    if not force_refresh and cache_key in _AUDIT_CACHE:
        ts, cached = _AUDIT_CACHE[cache_key]
        if (now_mono - ts) < _CACHE_TTL_SECONDS:
            items = cached["items"]
            if flag_id is not None:
                fid_str = str(flag_id)
                items = [
                    x
                    for x in items
                    if str(x.get("related_object_id") or "") == fid_str
                    or fid_str in str(x.get("log") or "")
                ]
            return {**cached, "items": items}

    if not profile["org_token"] and client is None:
        return {
            "available": False,
            "error": "Flagsmith audit log unavailable (org token not configured).",
            "items": [],
            "total": 0,
            "page": page,
            "page_size": page_size,
            "has_next": False,
            "source": "flagsmith",
            "evidence_level": "OBSERVED",
        }

    fs = client or FlagsmithClient(
        org_token=profile["org_token"],
        api_url=profile["api_url"],
        edge_api_url=profile["edge_api_url"],
        timeout=8.0,
    )
    try:
        raw_payload = await fs.get_audit_logs(
            project_id=pid or None,
            environment_key=env_k or None,
            page=page,
            page_size=page_size,
        )
        raw_results = raw_payload.get("results") or []
        normalized = [
            normalize_flagsmith_audit_entry(item)
            for item in raw_results
            if isinstance(item, dict)
        ]
        result = {
            "available": True,
            "error": None,
            "items": normalized,
            "total": int(raw_payload.get("count") or len(normalized)),
            "page": page,
            "page_size": page_size,
            "has_next": bool(raw_payload.get("next")),
            "source": "flagsmith",
            "evidence_level": "OBSERVED",
        }
        _AUDIT_CACHE[cache_key] = (now_mono, result)
        if flag_id is not None:
            fid_str = str(flag_id)
            filtered = [
                x
                for x in normalized
                if str(x.get("related_object_id") or "") == fid_str
                or fid_str in str(x.get("log") or "")
            ]
            return {**result, "items": filtered}
        return result
    except (FlagsmithAPIError, Exception) as exc:  # noqa: BLE001
        return {
            "available": False,
            "error": f"Flagsmith audit log unavailable: {exc}",
            "items": [],
            "total": 0,
            "page": page,
            "page_size": page_size,
            "has_next": False,
            "source": "flagsmith",
            "evidence_level": "OBSERVED",
        }


def find_matching_flagsmith_audit_entry(
    items: list[dict[str, Any]],
    *,
    feature_id: int | str | None = None,
    flag_key: str | None = None,
    environment_name: str | None = None,
    around_iso: str | None = None,
    window_minutes: int = 15,
) -> dict[str, Any] | None:
    """Find a matching Flagsmith audit entry by feature, environment, and time window."""
    target_dt = _parse_iso(around_iso)
    fid_str = str(feature_id) if feature_id is not None else None
    key_lower = (flag_key or "").strip().lower()
    env_lower = (environment_name or "").strip().lower()

    for entry in items:
        rel_id = str(entry.get("related_object_id") or "")
        log_lower = str(entry.get("log") or "").lower()
        feature_match = (fid_str is not None and rel_id == fid_str) or (
            bool(key_lower) and key_lower in log_lower
        )
        if not feature_match:
            continue

        entry_env = str(entry.get("environment_name") or "").strip().lower()
        if env_lower and entry_env and entry_env != env_lower:
            continue

        if target_dt is not None:
            entry_dt = _parse_iso(entry.get("created_date"))
            if entry_dt is not None:
                diff_sec = abs((entry_dt - target_dt).total_seconds())
                if diff_sec > window_minutes * 60:
                    continue

        return entry
    return None


async def detect_out_of_band_flagsmith_changes(
    session: Any,
    *,
    client: FlagsmithClient | None = None,
) -> dict[str, Any]:
    """Polling fallback (no public webhook tunnel): flagsmith audit entries without matching ReleaseGuard actions."""
    from datetime import timedelta

    from sqlalchemy import select

    from app.models import AuditLog, FeatureFlag, NotificationCategory
    from app.services.notification_service import create_notification

    res = await fetch_flagsmith_audit_logs(client=client, page=1, page_size=25, force_refresh=True)
    if not res.get("available"):
        return {"checked": False, "out_of_band_count": 0, "reason": res.get("error")}

    items = res.get("items") or []
    out_of_band: list[dict[str, Any]] = []
    for entry in items:
        rel_type = str(entry.get("related_object_type") or "").upper()
        if rel_type not in {"FEATURE", "FEATURE_STATE", "EF_VERSION", "SEGMENT"}:
            continue
        rel_id = entry.get("related_object_id")
        entry_dt = _parse_iso(entry.get("created_date")) or datetime.now(UTC)
        win_start = entry_dt - timedelta(minutes=15)
        win_end = entry_dt + timedelta(minutes=15)

        recent_rg = (
            await session.execute(
                select(AuditLog)
                .where(
                    AuditLog.created_at >= win_start,
                    AuditLog.created_at <= win_end,
                    AuditLog.event_action.in_(
                        [
                            "approval.executed",
                            "flagsmith.state_writeback",
                            "flagsmith.catalog_provisioned",
                            "flagsmith.segment_override_applied",
                        ]
                    ),
                )
                .limit(20)
            )
        ).scalars().all()
        if recent_rg:
            continue

        out_of_band.append(entry)
        if rel_id is not None:
            flag = (
                await session.execute(
                    select(FeatureFlag).where(FeatureFlag.flagsmith_feature_id == int(rel_id)).limit(1)
                )
            ).scalar_one_or_none()
            if flag is not None:
                details = dict(flag.lifecycle_details or {})
                details["out_of_band_change"] = {
                    "detected_at": datetime.now(UTC).isoformat(),
                    "log": entry.get("log"),
                    "author": entry.get("author_name"),
                }
                flag.lifecycle_details = details

        await create_notification(
            session,
            category=NotificationCategory.FLAG_HEALTH_ALERT,
            severity="warning",
            title="Out-of-Band Flagsmith Change Detected (Polling)",
            message=f"{entry.get('log')} (by {entry.get('author_name')})",
            resource_type="feature_flag",
            resource_id=str(rel_id or "flagsmith"),
            environment_name=entry.get("environment_name"),
            action_href="/audit-logs",
            dedupe_minutes=30,
        )

    return {"checked": True, "out_of_band_count": len(out_of_band), "items": out_of_band}

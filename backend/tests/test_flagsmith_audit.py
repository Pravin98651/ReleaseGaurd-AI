"""Unit tests for Flagsmith audit log normalization, pagination, error handling, and matching."""

from __future__ import annotations

import pytest

from app.integrations.flagsmith_client import FlagsmithAPIError
from app.services.flagsmith_audit import (
    clear_flagsmith_audit_cache,
    fetch_flagsmith_audit_logs,
    find_matching_flagsmith_audit_entry,
)


class _FakeAuditClient:
    def __init__(self, pages: dict[int, dict] | None = None, *, raise_exc: Exception | None = None):
        self.pages = pages or {}
        self.raise_exc = raise_exc

    async def get_audit_logs(self, *, project_id=None, environment_key=None, page=1, page_size=20):
        if self.raise_exc is not None:
            raise self.raise_exc
        return self.pages.get(page, {"count": 0, "next": None, "results": []})


@pytest.mark.asyncio
async def test_fetch_flagsmith_audit_logs_pagination_and_match() -> None:
    clear_flagsmith_audit_cache()
    client = _FakeAuditClient(
        pages={
            1: {
                "count": 2,
                "next": "https://api.flagsmith.com/api/v1/audit/?page=2",
                "results": [
                    {
                        "id": 101,
                        "created_date": "2026-11-27T10:02:00Z",
                        "log": "Flag state updated for new_payment_flow",
                        "author": {"first_name": "ReleaseGuard", "last_name": "Bot"},
                        "environment": {"name": "Development"},
                        "related_object_type": "FEATURE_STATE",
                        "related_object_id": 304846,
                    }
                ],
            },
            2: {
                "count": 2,
                "next": None,
                "results": [
                    {
                        "id": 102,
                        "created_date": "2026-11-27T09:00:00Z",
                        "log": "Other flag changed",
                        "author": {"first_name": "Admin", "last_name": "User"},
                        "environment": {"name": "Staging"},
                        "related_object_type": "FEATURE",
                        "related_object_id": 999,
                    }
                ],
            },
        }
    )

    p1 = await fetch_flagsmith_audit_logs(client=client, project_id=56055, page=1, page_size=1)
    assert p1["available"] is True
    assert p1["has_next"] is True
    assert p1["total"] == 2
    assert p1["items"][0]["source"] == "flagsmith"
    assert p1["items"][0]["evidence_level"] == "OBSERVED"

    match = find_matching_flagsmith_audit_entry(
        p1["items"],
        feature_id=304846,
        flag_key="new_payment_flow",
        environment_name="development",
        around_iso="2026-11-27T10:00:00Z",
    )
    assert match is not None
    assert match["id"] == 101

    no_match = find_matching_flagsmith_audit_entry(
        p1["items"],
        feature_id=777,
        flag_key="missing_flag",
        environment_name="development",
        around_iso="2026-11-27T10:00:00Z",
    )
    assert no_match is None

    p2 = await fetch_flagsmith_audit_logs(client=client, project_id=56055, page=2, page_size=1)
    assert p2["has_next"] is False
    assert p2["items"][0]["id"] == 102
    clear_flagsmith_audit_cache()


@pytest.mark.asyncio
async def test_fetch_flagsmith_audit_logs_handles_api_error() -> None:
    clear_flagsmith_audit_cache()
    client = _FakeAuditClient(raise_exc=FlagsmithAPIError(503, "Service unavailable"))
    res = await fetch_flagsmith_audit_logs(client=client, project_id=56055)
    assert res["available"] is False
    assert "Flagsmith audit log unavailable" in res["error"]
    assert res["items"] == []
    clear_flagsmith_audit_cache()


@pytest.mark.asyncio
async def test_detect_out_of_band_flagsmith_changes_polling(session_factory) -> None:
    from app.models import FeatureFlag, FlagType, Notification
    from app.services.flagsmith_audit import detect_out_of_band_flagsmith_changes
    from sqlalchemy import select

    clear_flagsmith_audit_cache()
    client = _FakeAuditClient(
        pages={
            1: {
                "count": 1,
                "next": None,
                "results": [
                    {
                        "id": 555,
                        "created_date": "2026-11-27T10:00:00Z",
                        "log": "Manual toggle in Flagsmith UI",
                        "author": {"first_name": "External", "last_name": "User"},
                        "environment": {"name": "Development"},
                        "related_object_type": "FEATURE_STATE",
                        "related_object_id": 304846,
                    }
                ],
            }
        }
    )
    async with session_factory() as session:
        flag = FeatureFlag(
            key="new_payment_flow",
            flag_type=FlagType.MULTIVARIATE,
            flagsmith_project_id=56055,
            flagsmith_feature_id=304846,
        )
        session.add(flag)
        await session.flush()

        res = await detect_out_of_band_flagsmith_changes(session, client=client)  # type: ignore[arg-type]
        assert res["checked"] is True
        assert res["out_of_band_count"] == 1
        assert flag.lifecycle_details.get("out_of_band_change") is not None
        notifs = (await session.execute(select(Notification))).scalars().all()
        assert len(notifs) == 1
    clear_flagsmith_audit_cache()

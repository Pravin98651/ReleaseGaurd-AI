"""Unit tests for Flagsmith lifecycle tag and description write-back."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import FeatureFlag, FlagLifecycleStatus, FlagType
from app.services.flagsmith_writeback import (
    MARKER_END,
    MARKER_START,
    merge_releaseguard_description_block,
    write_back_lifecycle_to_flagsmith,
)


def test_merge_description_block_idempotent_and_preserves_human_text() -> None:
    human = "Controls express checkout flow for NovaShop."
    first = merge_releaseguard_description_block(
        human,
        lifecycle_status="promoted",
        summary="Promoted express_token_v2 to 100%",
        pr_url="https://github.com/org/repo/pull/17",
        approver_name="ReleaseGuard Reviewer",
        timestamp="2026-11-27T10:00:00Z",
    )
    assert human in first
    assert MARKER_START in first
    assert MARKER_END in first
    assert "lifecycle_status: promoted" in first

    second = merge_releaseguard_description_block(
        first,
        lifecycle_status="cleanup_pr_created",
        summary="Opened cleanup Draft PR #21",
        pr_url="https://github.com/org/repo/pull/21",
        approver_name="ReleaseGuard Reviewer",
        timestamp="2026-11-27T10:05:00Z",
    )
    assert second.count(MARKER_START) == 1
    assert human in second
    assert "lifecycle_status: cleanup_pr_created" in second
    assert "lifecycle_status: promoted" not in second


class _MockWritebackClient:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.tags = [
            {"id": 1, "label": "checkout"},
            {"id": 2, "label": "rg:experimenting"},
            {"id": 3, "label": "rg:managed"},
        ]
        self.feature = {
            "id": 304846,
            "description": "Human description.",
            "tags": [1, 2, 3],
        }
        self.last_patch: dict | None = None

    async def list_tags(self, project_id):
        if self.fail:
            raise RuntimeError("Flagsmith API down")
        return list(self.tags)

    async def ensure_tag(self, project_id, label: str, *, color: str = "#6366f1"):
        for t in self.tags:
            if t["label"] == label:
                return t
        new_t = {"id": len(self.tags) + 10, "label": label}
        self.tags.append(new_t)
        return new_t

    async def get_feature(self, project_id, feature_id):
        return dict(self.feature)

    async def update_feature_metadata(self, project_id, feature_id, *, description=None, tag_ids=None):
        self.last_patch = {"description": description, "tags": tag_ids}
        return {"id": feature_id, "description": description, "tags": tag_ids}


@pytest.mark.asyncio
async def test_writeback_replaces_rg_tag_preserves_human_tags_and_never_raises(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    flag = FeatureFlag(
        key="new_payment_flow",
        flag_type=FlagType.MULTIVARIATE,
        flagsmith_project_id=56055,
        flagsmith_feature_id=304846,
        lifecycle_status=FlagLifecycleStatus.PROMOTED,
    )
    async with session_factory() as session:
        session.add(flag)
        await session.flush()

        mock_client = _MockWritebackClient()
        res = await write_back_lifecycle_to_flagsmith(
            session,
            mock_client,  # type: ignore[arg-type]
            flag=flag,
            lifecycle_status=FlagLifecycleStatus.PROMOTED,
            summary="Promoted express_token_v2",
            approver_name="Reviewer",
        )
        assert res["ok"] is True
        assert mock_client.last_patch is not None
        # Human tag 1 preserved, old rg:experimenting (2) removed, rg:managed (3) + new rg:promoted present
        assert 1 in mock_client.last_patch["tags"]
        assert 2 not in mock_client.last_patch["tags"]
        assert 3 in mock_client.last_patch["tags"]
        assert "Human description." in mock_client.last_patch["description"]

        # Failure never raises
        fail_client = _MockWritebackClient(fail=True)
        res_fail = await write_back_lifecycle_to_flagsmith(
            session,
            fail_client,  # type: ignore[arg-type]
            flag=flag,
            lifecycle_status=FlagLifecycleStatus.CLEANED_UP,
            summary="Retired",
        )
        assert res_fail["ok"] is False
        assert "warning" in res_fail

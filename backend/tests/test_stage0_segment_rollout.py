"""Unit tests for optional Stage 0 segment pre-rollout planning."""

from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import (
    FeatureFlag,
    FlagType,
    ProgressiveRolloutStage,
)
from app.services.progressive_delivery.rollout_service import ProgressiveDeliveryService


@pytest.mark.asyncio
async def test_stage_0_segment_optional_prestage_default_off_and_on(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with session_factory() as session:
        flag = FeatureFlag(
            key="new_payment_flow",
            flag_type=FlagType.MULTIVARIATE,
            flagsmith_project_id=56055,
            flagsmith_feature_id=304846,
        )
        session.add(flag)
        await session.flush()

        # Default behavior: no stage 0
        r_default = await ProgressiveDeliveryService.create_rollout(
            session,
            name="Default rollout",
            feature_flag_id=flag.id,
            environment="development",
            stage_percentages=[10, 50, 100],
        )
        stages_default = (
            (
                await session.execute(
                    select(ProgressiveRolloutStage)
                    .where(ProgressiveRolloutStage.rollout_id == r_default.id)
                    .order_by(ProgressiveRolloutStage.stage_number.asc())
                )
            )
            .scalars()
            .all()
        )
        assert [s.stage_number for s in stages_default] == [1, 2, 3]
        assert r_default.rollout_configuration.get("stage_0_segment") is None

        # Staging with Stage 0 enabled
        r_stage0 = await ProgressiveDeliveryService.create_rollout(
            session,
            name="Stage 0 segment rollout",
            feature_flag_id=flag.id,
            environment="staging",
            stage_percentages=[10, 50, 100],
            include_stage_0_segment=True,
            stage_0_segment_name="rg_internal_testers",
        )
        stages_0 = (
            (
                await session.execute(
                    select(ProgressiveRolloutStage)
                    .where(ProgressiveRolloutStage.rollout_id == r_stage0.id)
                    .order_by(ProgressiveRolloutStage.stage_number.asc())
                )
            )
            .scalars()
            .all()
        )
        assert [s.stage_number for s in stages_0] == [0, 1, 2, 3]
        assert stages_0[0].target_percentage == 0
        assert r_stage0.rollout_configuration["stage_0_segment"] == {
            "enabled": True,
            "segment_name": "rg_internal_testers",
        }

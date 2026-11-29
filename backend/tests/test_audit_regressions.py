"""Regression tests covering critical security, reliability, analytics, and agent fixes."""

from __future__ import annotations

import ast
import hashlib
import hmac
import json
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from app.agents.specialists.pr_agent import (
    _is_test_file,
    _remove_flag_from_python_source,
    _remove_flag_from_ts_source,
)
from app.analytics.bayesian import run_bayesian_analysis
from app.analytics.incidents import investigate_incident
from app.analytics.recommendations import RecommendationStatus, evaluate_recommendation
from app.core.security import sign_oauth_state, verify_oauth_state
from app.integrations.flagsmith_mcp import (
    FlagsmithMCPError,
    validate_tool_arguments,
)
from app.main import bootstrap_workspace_defaults, create_app
from app.models import (
    ActorType,
    ApprovalStatus,
    AuditLog,
    AuditStatus,
    ExperimentEvent,
    ExperimentEventType,
    FeatureFlag,
    FlagType,
    IntegrationProvider,
    PolicyCategory,
    ProgressiveRolloutStage,
    ProgressiveRolloutStatus,
    ProgressiveStageStatus,
    User,
    UserRole,
)
from app.services.analytics_queries import _env_state_summary
from app.services.dx.github_dx import (
    DXIntegrationError,
    GitHubIntegrationService,
    GitHubWebhookService,
)
from app.services.dx.reports_notifications import DeveloperNotificationService
from app.services.patch_validator import PatchValidator
from app.services.policy_engine import (
    PolicyEngine,
    PolicyViolationError,
    VerificationFailedError,
)
from app.services.progressive_delivery.metrics_guardrails import MetricCollectionService
from app.services.progressive_delivery.rollout_service import ProgressiveDeliveryService
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select


@pytest.mark.parametrize(
    "blocked_path",
    [
        "conftest.py",
        "tests/conftest.py",
        ".github/workflows/ci.yml",
        "pyproject.toml",
        "%2e%2e%2fescape.py",
        "CON.py",
    ],
)
def test_patch_validator_rejects_sensitive_encoded_and_reserved_paths(blocked_path: str) -> None:
    report = PatchValidator.validate(
        files_diff=[
            {
                "file_path": blocked_path,
                "action": "create",
                "before_code": "",
                "after_code": "x = 1\n",
            }
        ],
        generated_tests=[],
        base_files={},
    )
    assert report["validation_status"] == "failed"
    assert report["path_safety_ok"] is False


def test_patch_validator_rejects_test_collision_and_mismatched_before_code() -> None:
    collision = PatchValidator.validate(
        files_diff=[
            {
                "file_path": "tests/test_flag.py",
                "action": "create",
                "before_code": "",
                "after_code": "def test_ok() -> None:\n    assert True\n",
            }
        ],
        generated_tests=[
            {
                "file_path": "tests/test_flag.py",
                "content": "def test_dup() -> None:\n    assert True\n",
            }
        ],
        base_files={},
    )
    assert collision["validation_status"] == "failed"
    assert collision["overwrite_ok"] is False

    base_code = "def pay():\n    return 1\n\ndef extra():\n    return 2\n"
    spoofed = PatchValidator.validate(
        files_diff=[
            {
                "file_path": "app/pay.py",
                "action": "modify",
                "before_code": "return 1\n\ndef extra():\n",
                "after_code": "def pay():\n    return 2\n",
            }
        ],
        generated_tests=[],
        base_files={"app/pay.py": base_code},
    )
    assert spoofed["validation_status"] == "failed"
    assert spoofed["overwrite_ok"] is False


def test_pr_agent_test_file_detection_and_elif_ts_cleanup() -> None:
    assert _is_test_file("app/services/contest.py") is False
    assert _is_test_file("app/services/latest_checkout.py") is False
    assert _is_test_file("tests/contest.py") is True
    assert _is_test_file("src/checkout.test.tsx") is True

    py_src = (
        "def route(flagsmith, user_id, fallback):\n"
        "    if fallback:\n"
        "        return 'legacy'\n"
        "    elif flagsmith.is_feature_enabled('checkout_v2'):\n"
        "        return 'v2'\n"
        "    else:\n"
        "        return 'v1'\n"
    )
    cleaned_true = _remove_flag_from_python_source(py_src, flag_key="checkout_v2", keep_enabled=True)
    ast.parse(cleaned_true)
    assert "checkout_v2" not in cleaned_true
    assert "else:" in cleaned_true

    ts_src = (
        "export function Box({ flagsmith }: any) {\n"
        "  if (flagsmith.hasFeature('checkout_v2')) {\n"
        "    const cfg = { nested: { mode: 'v2' } };\n"
        "    return cfg;\n"
        "  } else {\n"
        "    return { mode: 'v1' };\n"
        "  }\n"
        "}\n"
    )
    cleaned_ts = _remove_flag_from_ts_source(ts_src, flag_key="checkout_v2", keep_enabled=True)
    assert "checkout_v2" not in cleaned_ts
    assert "nested: { mode: 'v2' }" in cleaned_ts
    assert "mode: 'v1'" not in cleaned_ts


def test_oauth_state_single_use_blocks_replay() -> None:
    state = sign_oauth_state({"purpose": "auth_login"})
    decoded = verify_oauth_state(state, consume_nonce=True)
    assert decoded["data"]["purpose"] == "auth_login"
    with pytest.raises(ValueError, match="already been used"):
        verify_oauth_state(state, consume_nonce=True)


@pytest.mark.asyncio
async def test_logout_tolerates_non_ascii_and_malformed_tokens(
    session_factory,
) -> None:
    app = create_app(session_factory=session_factory)
    async with session_factory() as session:
        await bootstrap_workspace_defaults(session)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp_bad = await client.post(
            "/api/v1/auth/logout",
            headers={"Authorization": "Bearer invalid.token"},
        )
        assert resp_bad.status_code == 200
        resp_non_ascii = await client.post(
            "/api/v1/auth/logout",
            headers=[(b"authorization", "Bearer \u2603.invalid".encode("utf-8"))],
        )
        assert resp_non_ascii.status_code == 200


@pytest.mark.asyncio
async def test_policy_engine_blocks_self_approval_when_distinct_enforced_and_marks_verifier_fail(
    session_factory,
) -> None:
    async with session_factory() as session:
        user = User(
            email="self@releaseguard.test",
            display_name="Self",
            role=UserRole.ADMIN,
            password_hash="not-used",
        )
        reviewer = User(
            email="reviewer@releaseguard.test",
            display_name="Reviewer",
            role=UserRole.ADMIN,
            password_hash="not-used",
        )
        session.add_all([user, reviewer])
        await session.flush()

        approval = await PolicyEngine.create_approval(
            session,
            action_type="flagsmith.toggle_flag",
            target_resource_type="feature_flag",
            target_resource_id=str(uuid.uuid4()),
            environment_name="production",
            title="Enable in prod",
            rationale="Rollout",
            action_payload={"flag_key": "checkout_v2", "enabled": True},
            expected_precondition={"enabled": False},
            requested_by_id=user.id,
        )
        await session.commit()

        async def _reval(_a):
            return {"ok": True}

        async def _ok_exec(_a):
            return {"ok": True}

        async def _bad_verify(_a, _r):
            return {"matches": False, "reason": "Live parity mismatch"}

        with pytest.raises(PolicyViolationError, match="independent approver"):
            await PolicyEngine.execute_approved_action(
                session,
                approval_id=approval.id,
                decided_by_id=user.id,
                comment="self-approve",
                revalidator=_reval,
                executor=_ok_exec,
                enforce_distinct_approver=True,
            )

        with pytest.raises(VerificationFailedError):
            await PolicyEngine.execute_approved_action(
                session,
                approval_id=approval.id,
                decided_by_id=reviewer.id,
                comment="approved",
                revalidator=_reval,
                executor=_ok_exec,
                post_verifier=_bad_verify,
                enforce_distinct_approver=True,
            )
        await session.refresh(approval)
        assert approval.status == ApprovalStatus.FAILED

        approval2 = await PolicyEngine.create_approval(
            session,
            action_type="flagsmith.toggle_flag",
            target_resource_type="feature_flag",
            target_resource_id=str(uuid.uuid4()),
            environment_name="production",
            title="Enable in prod 2",
            rationale="Rollout",
            action_payload={"flag_key": "checkout_v2", "enabled": True},
            expected_precondition={"enabled": False},
            requested_by_id=user.id,
        )
        await session.commit()

        async def _crashing_verify(_a, _r):
            raise RuntimeError("Edge readback timeout")

        with pytest.raises(VerificationFailedError, match="Edge readback timeout"):
            await PolicyEngine.execute_approved_action(
                session,
                approval_id=approval2.id,
                decided_by_id=reviewer.id,
                comment="approved",
                revalidator=_reval,
                executor=_ok_exec,
                post_verifier=_crashing_verify,
                enforce_distinct_approver=True,
            )
        await session.refresh(approval2)
        assert approval2.status == ApprovalStatus.FAILED


@pytest.mark.asyncio
async def test_progressive_advance_prod_requires_approval_and_guardrail_denom_not_diluted(
    session_factory,
) -> None:
    async with session_factory() as session:
        op = User(
            email="op@releaseguard.test",
            display_name="Operator",
            role=UserRole.ADMIN,
            password_hash="not-used",
        )
        session.add(op)
        await session.flush()
        flag = FeatureFlag(
            key="checkout_guard_test",
            flagsmith_project_id=1,
            description="Guardrail denom flag",
            flag_type=FlagType.STANDARD,
            env_states={"production": {"enabled": True, "rollout_percentage": 1}},
        )
        session.add(flag)
        await session.flush()

        rollout = await ProgressiveDeliveryService.create_rollout(
            session,
            name="Prod Rollout",
            feature_flag_id=flag.id,
            environment="production",
            stage_percentages=[1, 100],
            observation_config={
                "minimum_observation_seconds": 60,
                "maximum_observation_seconds": 300,
                "minimum_sample_size": 10,
                "maximum_metric_age_seconds": 300,
                "required_healthy_evaluations": 1,
            },
            guardrails_spec=[
                {
                    "metric_key": "payment_failed",
                    "operator": "greater_than",
                    "threshold": 0.05,
                    "severity": "critical",
                    "minimum_sample_size": 10,
                    "consecutive_breach_count": 1,
                    "action": "recommend_rollback",
                }
            ],
        )
        stages = (
            await session.execute(
                select(ProgressiveRolloutStage)
                .where(ProgressiveRolloutStage.rollout_id == rollout.id)
                .order_by(ProgressiveRolloutStage.stage_number)
            )
        ).scalars().all()
        s1, s2 = stages[0], stages[1]
        s1.status = ProgressiveStageStatus.PASSED
        rollout.current_stage_id = s1.id
        rollout.current_percentage = 1
        rollout.status = ProgressiveRolloutStatus.ADVANCE_RECOMMENDED
        await session.flush()

        # Seed 10 exposures, 10 started, 9 completed, 1 payment_failed = 30 events -> real failure rate 10% (0.1), NOT 1/30 (0.033)
        now = datetime.now(UTC)
        for idx in range(10):
            uid = f"u-{idx}"
            session.add(
                ExperimentEvent(
                    event_id=f"exp-{idx}",
                    flag_key=flag.key,
                    environment_name="production",
                    variation_key="treatment",
                    event_type=ExperimentEventType.FEATURE_VARIATION_ASSIGNED,
                    user_identifier=uid,
                    occurred_at=now,
                )
            )
            session.add(
                ExperimentEvent(
                    event_id=f"st-{idx}",
                    flag_key=flag.key,
                    environment_name="production",
                    variation_key="treatment",
                    event_type=ExperimentEventType.CHECKOUT_STARTED,
                    user_identifier=uid,
                    occurred_at=now,
                )
            )
            session.add(
                ExperimentEvent(
                    event_id=f"out-{idx}",
                    flag_key=flag.key,
                    environment_name="production",
                    variation_key="treatment",
                    event_type=(
                        ExperimentEventType.PAYMENT_FAILED
                        if idx == 0
                        else ExperimentEventType.CHECKOUT_COMPLETED
                    ),
                    user_identifier=uid,
                    occurred_at=now,
                )
            )
        await session.flush()
        snapshots = await MetricCollectionService.collect_stage_metrics(session, rollout, s1)
        pf_snap = next(s for s in snapshots if s.metric_key == "payment_failed")
        assert pf_snap.metric_value == pytest.approx(0.1, abs=1e-4)

        advanced = await ProgressiveDeliveryService.advance_stage(
            session,
            rollout,
            actor_id=op.id,
        )
        assert advanced.status == ProgressiveRolloutStatus.AWAITING_APPROVAL
        await session.refresh(s2)
        assert s2.status == ProgressiveStageStatus.AWAITING_APPROVAL
        assert s2.approval_id is not None


def test_recommendations_abandonment_breach_and_zero_control_relative_lift() -> None:
    analysis = run_bayesian_analysis(
        control_exposures=40,
        control_conversions=0,
        treatment_exposures=40,
        treatment_conversions=8,
        control_errors=0,
        treatment_errors=0,
        control_abandoned=2,
        treatment_abandoned=12,
        mc_samples=2_000,
    )
    assert analysis.comparison.relative_lift_mean <= 25.0
    rec = evaluate_recommendation(analysis, environment_name="production")
    assert rec.recommendation == RecommendationStatus.RECOMMEND_ROLLBACK
    assert any(t.metric == "checkout_abandoned_delta" and t.met for t in rec.triggers)


def test_ssrf_webhook_lookalike_rejection_and_unmerged_pr_incident_exclusion() -> None:
    with pytest.raises(DXIntegrationError):
        DeveloperNotificationService._validate_webhook_url(
            "https://slack.com.attacker.example/services/a/b", IntegrationProvider.SLACK
        )
    with pytest.raises(DXIntegrationError):
        DeveloperNotificationService._validate_webhook_url(
            "https://discord.com.attacker.example/api/webhooks/1/x", IntegrationProvider.DISCORD
        )
    DeveloperNotificationService._validate_webhook_url(
        "https://hooks.slack.com/services/T000/B000/XXXX", IntegrationProvider.SLACK
    )
    DeveloperNotificationService._validate_webhook_url(
        "https://discord.com/api/webhooks/1234/token", IntegrationProvider.DISCORD
    )

    t0 = datetime(2026, 11, 25, 14, 0, tzinfo=UTC)
    events = [
        {"event_id": f"c{i}", "variation_key": "v1", "event_type": "feature_variation_assigned", "user_identifier": f"cu{i}", "occurred_at": t0}
        for i in range(15)
    ] + [
        {"event_id": f"cc{i}", "variation_key": "v1", "event_type": "checkout_completed", "user_identifier": f"cu{i}", "occurred_at": t0}
        for i in range(15)
    ] + [
        {"event_id": f"t{i}", "variation_key": "v2", "event_type": "feature_variation_assigned", "user_identifier": f"tu{i}", "occurred_at": t0 + timedelta(minutes=10)}
        for i in range(15)
    ] + [
        {"event_id": f"tf{i}", "variation_key": "v2", "event_type": "payment_failed", "user_identifier": f"tu{i}", "occurred_at": t0 + timedelta(minutes=10)}
        for i in range(6)
    ]
    res = investigate_incident(
        events=events,
        pull_requests=[
            {
                "id": "open-pr-reanalyzed",
                "github_pr_number": 99,
                "title": "Unmerged Draft PR",
                "state": "open",
                "merged_at": None,
                "updated_at": t0 + timedelta(minutes=9),
            }
        ],
        flag_key="checkout_v2",
        environment_name="production",
        now=t0 + timedelta(minutes=20),
    )
    assert all(c.source_type != "pull_request" for c in res.temporal_correlations)


@pytest.mark.asyncio
async def test_webhook_hmac_before_delivery_dedupe_and_csv_sanitization(
    session_factory,
) -> None:
    app = create_app(session_factory=session_factory)
    async with session_factory() as session:
        await bootstrap_workspace_defaults(session)
        await GitHubIntegrationService.connect_installation(
            session,
            installation_id=777,
            account_login="acme",
            webhook_secret="real-secret-key",
        )
        session.add(
            AuditLog(
                actor_type=ActorType.SYSTEM,
                policy_category=PolicyCategory.A,
                event_action="=cmd|' /C calc'!A0",
                resource_type="feature_flag",
                status=AuditStatus.SUCCESS,
                details={"note": "normal"},
            )
        )
        await session.commit()

        payload = {"installation": {"id": 777}, "action": "opened"}
        body_bytes = json.dumps(payload).encode("utf-8")
        good_sig = "sha256=" + hmac.new(b"real-secret-key", body_bytes, hashlib.sha256).hexdigest()

        ev = await GitHubWebhookService.receive_webhook(
            session,
            delivery_id="deliv-1",
            event_type="pull_request",
            raw_body=body_bytes,
            payload=payload,
            signature_header=good_sig,
            webhook_secret="real-secret-key",
        )
        await session.commit()
        assert ev.delivery_id == "deliv-1"

        # Forged signature MUST still raise 401 even for existing delivery_id
        with pytest.raises(DXIntegrationError) as exc_info:
            await GitHubWebhookService.receive_webhook(
                session,
                delivery_id="deliv-1",
                event_type="pull_request",
                raw_body=body_bytes,
                payload=payload,
                signature_header="sha256=deadbeef",
                webhook_secret="real-secret-key",
            )
        assert exc_info.value.status_code == 401

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        csv_resp = await client.get("/api/v1/audit-logs/export?format=csv")
        assert csv_resp.status_code == 200
        assert "'=cmd" in csv_resp.text


def test_zero_rollout_pct_not_treated_as_100_and_mcp_schema_validation() -> None:
    fake_flag = SimpleNamespace(env_states={"production": {"enabled": True, "rollout_percentage": 0}})
    is_on, is_off, is_grad = _env_state_summary(fake_flag, "production")  # type: ignore[arg-type]
    assert is_on is False
    assert is_grad is False
    assert is_off is True

    schema = {
        "type": "object",
        "required": ["environment_api_key", "feature", "enabled"],
        "properties": {
            "environment_api_key": {"type": "string"},
            "feature": {"type": "integer"},
            "enabled": {"type": "boolean"},
        },
    }
    with pytest.raises(FlagsmithMCPError, match="boolean"):
        validate_tool_arguments(
            schema,
            {"environment_api_key": "k", "feature": 123, "enabled": "true"},
        )

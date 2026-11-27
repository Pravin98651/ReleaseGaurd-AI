"""Unit tests for Flagsmith native experiment results mapping and reconciliation."""

from __future__ import annotations

from datetime import UTC, datetime

from app.analytics.bayesian import analyze_experiment_events
from app.analytics.recommendations import (
    evaluate_experiment_readiness,
    map_flagsmith_native_results,
    reconcile_native_and_local_results,
)


def _sample_events(ctrl_conv: int, trt_conv: int, n_per_arm: int = 120) -> list[dict]:
    events: list[dict] = []
    now = datetime.now(UTC)
    for i in range(n_per_arm):
        uid_c = f"ctrl_{i}"
        events.append(
            {
                "event_id": f"exp_c_{i}",
                "variation_key": "control",
                "event_type": "feature_variation_assigned",
                "user_identifier": uid_c,
                "occurred_at": now,
            }
        )
        if i < ctrl_conv:
            events.append(
                {
                    "event_id": f"conv_c_{i}",
                    "variation_key": "control",
                    "event_type": "payment_completed",
                    "user_identifier": uid_c,
                    "occurred_at": now,
                }
            )
        uid_t = f"trt_{i}"
        events.append(
            {
                "event_id": f"exp_t_{i}",
                "variation_key": "express_token_v2",
                "event_type": "feature_variation_assigned",
                "user_identifier": uid_t,
                "occurred_at": now,
            }
        )
        if i < trt_conv:
            events.append(
                {
                    "event_id": f"conv_t_{i}",
                    "variation_key": "express_token_v2",
                    "event_type": "payment_completed",
                    "user_identifier": uid_t,
                    "occurred_at": now,
                }
            )
    return events


def test_map_and_reconcile_aligned_native_results() -> None:
    events = _sample_events(ctrl_conv=15, trt_conv=45, n_per_arm=120)
    analysis = analyze_experiment_events(
        events,
        experiment_id="exp-506",
        analytics_mode="flagsmith_native",
        control_variation="control",
        treatment_variation="express_token_v2",
        primary_metric="payment_completed",
        mc_samples=2000,
        seed=42,
    )
    native_res = {
        "available": True,
        "status_code": 200,
        "results": {
            "results": {
                "as_of": datetime.now(UTC).isoformat(),
                "is_final": False,
                "payload": {
                    "srm_p_value": None,
                    "metrics": [
                        {
                            "metric_id": 487,
                            "variants": {
                                "control": {"n": 122, "sum": 16.0, "sum_squares": 16.0},
                                "express_token_v2": {"n": 139, "sum": 46.0, "sum_squares": 46.0},
                            },
                            "inference": {
                                "express_token_v2": {
                                    "lift": 1.523,
                                    "ci_low": 0.22,
                                    "ci_high": 2.826,
                                    "chance_to_win": 0.989,
                                }
                            },
                        }
                    ],
                },
            }
        },
    }
    summary = map_flagsmith_native_results(native_res)
    assert summary["available"] is True
    assert summary["metric_id"] == 487
    assert summary["variants"]["express_token_v2"]["n"] == 139
    assert summary["inference"]["express_token_v2"]["chance_to_win"] == 0.989

    rec = reconcile_native_and_local_results(
        analysis,
        summary,
        control_variation="control",
        treatment_variation="express_token_v2",
    )
    assert rec["status"] == "aligned"
    assert rec["agreed"] is True

    summary["reconciliation"] = rec
    readiness = evaluate_experiment_readiness(
        analysis=analysis,
        experiment_status="running",
        analytics_mode="flagsmith_native",
        flagsmith_experiment_id="506",
        started_at=datetime.now(UTC),
        latest_event_at=datetime.now(UTC),
        native_summary=summary,
    )
    assert readiness.is_ready_for_winner_decision is True


def test_reconcile_disagreement_blocks_winner_readiness() -> None:
    # Local says treatment wins strongly, native says treatment loses strongly
    events = _sample_events(ctrl_conv=15, trt_conv=45, n_per_arm=120)
    analysis = analyze_experiment_events(
        events,
        experiment_id="exp-506",
        analytics_mode="flagsmith_native",
        control_variation="control",
        treatment_variation="express_token_v2",
        primary_metric="payment_completed",
        mc_samples=2000,
        seed=42,
    )
    native_res = {
        "available": True,
        "status_code": 200,
        "results": {
            "results": {
                "as_of": datetime.now(UTC).isoformat(),
                "is_final": False,
                "payload": {
                    "srm_p_value": None,
                    "metrics": [
                        {
                            "metric_id": 487,
                            "variants": {
                                "control": {"n": 120, "sum": 45.0, "sum_squares": 45.0},
                                "express_token_v2": {"n": 120, "sum": 15.0, "sum_squares": 15.0},
                            },
                            "inference": {
                                "express_token_v2": {
                                    "lift": -0.66,
                                    "ci_low": -0.9,
                                    "ci_high": -0.3,
                                    "chance_to_win": 0.02,
                                }
                            },
                        }
                    ],
                },
            }
        },
    }
    summary = map_flagsmith_native_results(native_res)
    rec = reconcile_native_and_local_results(
        analysis,
        summary,
        control_variation="control",
        treatment_variation="express_token_v2",
    )
    assert rec["status"] == "disagreement"
    assert rec["agreed"] is False

    summary["reconciliation"] = rec
    readiness = evaluate_experiment_readiness(
        analysis=analysis,
        experiment_status="running",
        analytics_mode="flagsmith_native",
        flagsmith_experiment_id="506",
        started_at=datetime.now(UTC),
        latest_event_at=datetime.now(UTC),
        native_summary=summary,
    )
    assert readiness.is_ready_for_winner_decision is False
    assert any(c.key == "flagsmith_native_reconciliation" and not c.passed for c in readiness.checks)

"""Unit tests for Flagsmith dashboard deep-link builders."""

from __future__ import annotations

from app.integrations.flagsmith_links import (
    build_audit_log_url,
    build_environment_url,
    build_experiment_url,
    build_feature_url,
    build_segment_url,
)


def test_flagsmith_deep_links_confirmed_patterns() -> None:
    base = "https://app.flagsmith.com/"
    assert (
        build_environment_url(56055, "env_dev_key", base_url=base)
        == "https://app.flagsmith.com/project/56055/environment/env_dev_key/features"
    )
    assert (
        build_feature_url(56055, "env_dev_key", 304846, base_url=base)
        == "https://app.flagsmith.com/project/56055/environment/env_dev_key/features?feature=304846"
    )
    assert (
        build_experiment_url(56055, "env_dev_key", 506, base_url=base)
        == "https://app.flagsmith.com/project/56055/environment/env_dev_key/experiments/506"
    )
    assert (
        build_segment_url(56055, 1204194, base_url=base)
        == "https://app.flagsmith.com/project/56055/segments/1204194"
    )
    assert (
        build_audit_log_url(56055, base_url=base)
        == "https://app.flagsmith.com/project/56055/audit-log"
    )


def test_flagsmith_deep_links_return_none_when_ids_missing() -> None:
    assert build_environment_url(None, "env_dev_key") is None
    assert build_environment_url(56055, "") is None
    assert build_feature_url(56055, "env_dev_key", None) is None
    assert build_experiment_url(56055, "", 506) is None
    assert build_segment_url(56055, None) is None
    assert build_audit_log_url(None) is None

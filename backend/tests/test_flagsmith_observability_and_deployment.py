"""Tests for Cloud vs self-hosted Flagsmith profile isolation and observability endpoint."""

from __future__ import annotations

import pytest

from app.core.config import get_settings
from app.integrations.flagsmith_cli import resolve_flagsmith_profile


def test_cloud_and_self_hosted_credential_isolation(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FLAGSMITH_ORG_TOKEN", "cloud_org_tok")
    monkeypatch.setenv("FLAGSMITH_PROJECT_ID", "56055")
    monkeypatch.setenv("FLAGSMITH_DEV_ENV_KEY", "cloud_dev_key")
    monkeypatch.setenv("FLAGSMITH_SELF_HOSTED_ORG_TOKEN", "local_org_tok")
    monkeypatch.setenv("FLAGSMITH_SELF_HOSTED_PROJECT_ID", "1")
    monkeypatch.setenv("FLAGSMITH_SELF_HOSTED_DEV_ENV_KEY", "local_dev_key")
    monkeypatch.setenv("FLAGSMITH_SELF_HOSTED_API_URL", "http://localhost:8200/api/v1")

    monkeypatch.setenv("FLAGSMITH_DEPLOYMENT_MODE", "cloud")
    get_settings.cache_clear()
    cloud = resolve_flagsmith_profile()
    assert cloud["deployment_mode"] == "cloud"
    assert cloud["api_url"] == "https://api.flagsmith.com/api/v1"
    assert cloud["mcp_url"] == "https://mcp.flagsmith.com"
    assert cloud["org_token"] == "cloud_org_tok"
    assert cloud["project_id"] == "56055"

    monkeypatch.setenv("FLAGSMITH_DEPLOYMENT_MODE", "self_hosted")
    get_settings.cache_clear()
    local = resolve_flagsmith_profile()
    assert local["deployment_mode"] == "self_hosted"
    assert local["api_url"] == "http://localhost:8200/api/v1"
    assert local["org_token"] == "local_org_tok"
    assert local["project_id"] == "1"
    assert local["dev_env_key"] == "local_dev_key"
    get_settings.cache_clear()

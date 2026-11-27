"""Unit tests for Flagsmith CLI v2 adapter (availability, JSON, timeout, injection, redaction)."""

from __future__ import annotations

import json
import subprocess
from types import SimpleNamespace

import pytest

from app.integrations.flagsmith_cli import (
    FlagsmithCLIAdapter,
    FlagsmithCLIError,
    resolve_flagsmith_profile,
)


def test_cli_adapter_rejects_invalid_arguments() -> None:
    adapter = FlagsmithCLIAdapter(binary="flagsmith", org_token="ser.secret123", project_id="56055")
    with pytest.raises(FlagsmithCLIError, match="Invalid"):
        adapter.evaluate_flags("env_key; rm -rf /")
    with pytest.raises(FlagsmithCLIError, match="Invalid"):
        adapter.list_flags(project_id="56055 && whoami")


def test_cli_adapter_version_read_json_and_redaction(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("shutil.which", lambda _: "/usr/local/bin/flagsmith")

    def fake_run(cmd, **kwargs):
        if "--version" in cmd:
            return SimpleNamespace(returncode=0, stdout="flagsmith version 2.0.0\n", stderr="")
        if "evaluate" in cmd:
            return SimpleNamespace(
                returncode=0,
                stdout=json.dumps({"flags": {"new_payment_flow": {"enabled": True}}}),
                stderr="",
            )
        return SimpleNamespace(returncode=0, stdout=json.dumps({"results": [{"id": 1, "name": "checkout_v2"}]}), stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    adapter = FlagsmithCLIAdapter(binary="flagsmith", org_token="ghp_SuperSecretTokenValue1234567890", project_id="56055")
    cfg = adapter.inspect_config()
    assert cfg["cli_binary_found"] is True
    assert cfg["cli_version"] == "flagsmith version 2.0.0"
    assert "ghp_" not in json.dumps(cfg)

    flags = adapter.list_flags()
    assert len(flags) == 1
    assert flags[0]["name"] == "checkout_v2"

    ev = adapter.evaluate_flags("dev_env_key", identifier="user_1")
    assert ev["flags"]["new_payment_flow"]["enabled"] is True


def test_cli_adapter_timeout_and_auth_error_redacted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("shutil.which", lambda _: "/usr/local/bin/flagsmith")

    def fake_timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="flagsmith", timeout=5)

    monkeypatch.setattr(subprocess, "run", fake_timeout)
    adapter = FlagsmithCLIAdapter(binary="flagsmith", org_token="tok", project_id="56055", timeout_seconds=5)
    with pytest.raises(FlagsmithCLIError, match="timed out") as exc_info:
        adapter.list_flags()
    assert exc_info.value.timed_out is True

    def fake_auth_fail(*args, **kwargs):
        return SimpleNamespace(returncode=1, stdout="", stderr="401 Unauthorized ghp_SuperSecretTokenValue1234567890")

    monkeypatch.setattr(subprocess, "run", fake_auth_fail)
    with pytest.raises(FlagsmithCLIError) as auth_err:
        adapter.list_flags()
    assert "ghp_SuperSecretTokenValue1234567890" not in auth_err.value.message


def test_resolve_flagsmith_profile_cloud_vs_self_hosted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FLAGSMITH_DEPLOYMENT_MODE", "self_hosted")
    monkeypatch.setenv("FLAGSMITH_SELF_HOSTED_API_URL", "http://localhost:8200/api/v1")
    monkeypatch.setenv("FLAGSMITH_SELF_HOSTED_ORG_TOKEN", "self_tok")
    monkeypatch.setenv("FLAGSMITH_ORG_TOKEN", "cloud_tok")
    from app.core.config import get_settings

    get_settings.cache_clear()
    prof = resolve_flagsmith_profile()
    assert prof["deployment_mode"] == "self_hosted"
    assert prof["api_url"] == "http://localhost:8200/api/v1"
    assert prof["org_token"] == "self_tok"
    get_settings.cache_clear()

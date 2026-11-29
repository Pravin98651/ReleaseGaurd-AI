"""Typed, fail-closed Python adapter for Flagsmith CLI v2 (subprocess without shell interpolation)."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from typing import Any

from app.core.config import get_settings
from app.core.security import scrub_secrets

_SAFE_TOKEN_RE = re.compile(r"^[A-Za-z0-9._:@-]+$")
_ALLOWED_CLI_SUBCOMMANDS = frozenset({"--version", "api", "evaluate"})


class FlagsmithCLIError(Exception):
    """Raised when Flagsmith CLI v2 execution fails or receives invalid arguments."""

    def __init__(
        self,
        message: str,
        *,
        returncode: int | None = None,
        stderr: str = "",
        timed_out: bool = False,
    ) -> None:
        super().__init__(scrub_secrets(message))
        self.message = scrub_secrets(message)
        self.returncode = returncode
        self.stderr = scrub_secrets(stderr)
        self.timed_out = timed_out


@dataclass(frozen=True)
class FlagsmithCLIResult:
    command: list[str]
    returncode: int
    stdout: str
    stderr: str
    parsed_json: Any | None = None
    truncated: bool = False


def resolve_flagsmith_profile(settings: Any | None = None) -> dict[str, Any]:
    """Resolve active Cloud vs self-hosted Flagsmith endpoints without mixing credentials."""
    cfg = settings or get_settings()
    mode = (getattr(cfg, "FLAGSMITH_DEPLOYMENT_MODE", "cloud") or "cloud").strip().lower()
    if mode == "self_hosted":
        api_url = (cfg.FLAGSMITH_SELF_HOSTED_API_URL or "http://localhost:8200/api/v1").rstrip("/")
        edge_url = (cfg.FLAGSMITH_SELF_HOSTED_EDGE_API_URL or api_url).rstrip("/")
        ui_url = (cfg.FLAGSMITH_SELF_HOSTED_UI_BASE_URL or "http://localhost:8200").rstrip("/")
        mcp_url = (cfg.FLAGSMITH_SELF_HOSTED_MCP_URL or "").strip()
        cli_api_url = (cfg.FLAGSMITH_SELF_HOSTED_CLI_API_URL or api_url).rstrip("/")
        org_token = (cfg.FLAGSMITH_SELF_HOSTED_ORG_TOKEN or "").strip()
        project_id = (cfg.FLAGSMITH_SELF_HOSTED_PROJECT_ID or "").strip()
        dev_key = (cfg.FLAGSMITH_SELF_HOSTED_DEV_ENV_KEY or "").strip()
        staging_key = (cfg.FLAGSMITH_SELF_HOSTED_STAGING_ENV_KEY or "").strip()
        prod_key = (cfg.FLAGSMITH_SELF_HOSTED_PROD_ENV_KEY or "").strip()
    else:
        mode = "cloud"
        api_url = (cfg.FLAGSMITH_API_URL or "https://api.flagsmith.com/api/v1").rstrip("/")
        edge_url = (cfg.FLAGSMITH_EDGE_API_URL or "https://edge.api.flagsmith.com/api/v1").rstrip("/")
        ui_url = (cfg.FLAGSMITH_UI_BASE_URL or "https://app.flagsmith.com").rstrip("/")
        mcp_url = (cfg.FLAGSMITH_MCP_URL or "https://mcp.flagsmith.com").strip()
        cli_api_url = (cfg.FLAGSMITH_CLI_API_URL or api_url).rstrip("/")
        org_token = (cfg.FLAGSMITH_ORG_TOKEN or "").strip()
        project_id = (cfg.FLAGSMITH_PROJECT_ID or "").strip()
        dev_key = (cfg.FLAGSMITH_DEV_ENV_KEY or "").strip()
        staging_key = (cfg.FLAGSMITH_STAGING_ENV_KEY or "").strip()
        prod_key = (cfg.FLAGSMITH_PROD_ENV_KEY or "").strip()

    return {
        "deployment_mode": mode,
        "api_url": api_url,
        "edge_api_url": edge_url,
        "ui_base_url": ui_url,
        "mcp_url": mcp_url,
        "cli_api_url": cli_api_url,
        "org_token": org_token,
        "project_id": project_id,
        "dev_env_key": dev_key,
        "staging_env_key": staging_key,
        "prod_env_key": prod_key,
    }


def _validate_safe_arg(value: str, label: str, *, allow_at: bool = False) -> str:
    cleaned = (value or "").strip()
    if (
        not cleaned
        or ".." in cleaned
        or "/" in cleaned
        or "\\" in cleaned
        or cleaned.startswith("-")
        or not _SAFE_TOKEN_RE.match(cleaned)
        or (not allow_at and "@" in cleaned)
    ):
        raise FlagsmithCLIError(f"Invalid {label}: contains disallowed characters or is empty.")
    return cleaned


class FlagsmithCLIAdapter:
    """Subprocess-based adapter for Flagsmith CLI v2 with strict allowlisted commands."""

    def __init__(
        self,
        *,
        binary: str | None = None,
        api_url: str | None = None,
        org_token: str | None = None,
        project_id: str | None = None,
        timeout_seconds: int | None = None,
        max_output_bytes: int | None = None,
    ) -> None:
        cfg = get_settings()
        profile = resolve_flagsmith_profile(cfg)
        self.binary = binary or cfg.FLAGSMITH_CLI_BIN or "flagsmith"
        self.deployment_mode = profile["deployment_mode"]
        self.api_url = (api_url or profile["cli_api_url"]).rstrip("/")
        self.edge_api_url = profile["edge_api_url"]
        self.org_token = org_token if org_token is not None else profile["org_token"]
        self.project_id = project_id if project_id is not None else profile["project_id"]
        self.timeout_seconds = timeout_seconds or int(cfg.FLAGSMITH_CLI_TIMEOUT_SECONDS)
        self.max_output_bytes = max_output_bytes or int(cfg.FLAGSMITH_CLI_MAX_OUTPUT_BYTES)

    def resolve_binary(self) -> str | None:
        return shutil.which(self.binary)

    def _run(
        self,
        args: list[str],
        *,
        expect_json: bool = False,
        extra_env: dict[str, str] | None = None,
    ) -> FlagsmithCLIResult:
        if not args or args[0] not in _ALLOWED_CLI_SUBCOMMANDS:
            raise FlagsmithCLIError("Disallowed Flagsmith CLI subcommand; only read-only commands are permitted.")
        bin_path = self.resolve_binary()
        if not bin_path:
            raise FlagsmithCLIError(f"Flagsmith CLI binary '{self.binary}' not found on PATH.")

        cmd = [bin_path, *args]
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": os.environ.get("HOME", "/tmp"),
        }
        if self.org_token:
            env["FLAGSMITH_API_KEY"] = self.org_token
        if extra_env:
            env.update(extra_env)

        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                shell=False,
                env=env,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise FlagsmithCLIError(
                f"Flagsmith CLI timed out after {self.timeout_seconds}s.",
                timed_out=True,
            ) from exc
        except OSError as exc:
            raise FlagsmithCLIError(f"Flagsmith CLI execution error: {exc}") from exc

        raw_out = proc.stdout or ""
        raw_err = proc.stderr or ""
        truncated = False
        if len(raw_out.encode("utf-8", errors="ignore")) > self.max_output_bytes:
            raw_out = raw_out[: self.max_output_bytes]
            truncated = True

        safe_out = scrub_secrets(raw_out)
        safe_err = scrub_secrets(raw_err)
        if proc.returncode != 0:
            raise FlagsmithCLIError(
                f"Flagsmith CLI exited with code {proc.returncode}: {safe_err or safe_out}".strip(),
                returncode=proc.returncode,
                stderr=safe_err,
            )

        parsed = None
        if expect_json:
            try:
                parsed = json.loads(raw_out) if raw_out.strip() else {}
            except json.JSONDecodeError as exc:
                raise FlagsmithCLIError(
                    f"Flagsmith CLI returned invalid JSON: {exc}",
                    returncode=proc.returncode,
                    stderr=safe_err,
                ) from exc

        return FlagsmithCLIResult(
            command=[self.binary, *args],
            returncode=proc.returncode,
            stdout=safe_out,
            stderr=safe_err,
            parsed_json=parsed,
            truncated=truncated,
        )

    def get_version(self) -> str | None:
        bin_path = self.resolve_binary()
        if not bin_path:
            return None
        res = self._run(["--version"], expect_json=False)
        return res.stdout.strip() or None

    def inspect_config(self) -> dict[str, Any]:
        bin_path = self.resolve_binary()
        version: str | None = None
        available = False
        if bin_path:
            try:
                version = self.get_version()
                available = version is not None
            except FlagsmithCLIError:
                available = False
        return {
            "cli_binary_found": bool(bin_path),
            "cli_binary_path": bin_path,
            "cli_version": version,
            "cli_available": available,
            "deployment_mode": self.deployment_mode,
            "api_url": self.api_url,
            "project_id": self.project_id or None,
            "auth_configured": bool(self.org_token),
        }

    def list_flags(self, *, project_id: str | int | None = None) -> list[dict[str, Any]]:
        pid = _validate_safe_arg(str(project_id or self.project_id), "project_id")
        if not self.org_token:
            raise FlagsmithCLIError("Flagsmith CLI authentication not configured (missing org token).")
        res = self._run(
            ["api", f"/projects/{pid}/features/", "--api", self.api_url],
            expect_json=True,
        )
        data = res.parsed_json
        if isinstance(data, dict) and isinstance(data.get("results"), list):
            return list(data["results"])
        if isinstance(data, list):
            return list(data)
        return []

    def inspect_flag(
        self,
        flag_id: str | int,
        *,
        project_id: str | int | None = None,
    ) -> dict[str, Any]:
        pid = _validate_safe_arg(str(project_id or self.project_id), "project_id")
        fid = _validate_safe_arg(str(flag_id), "flag_id")
        if not self.org_token:
            raise FlagsmithCLIError("Flagsmith CLI authentication not configured (missing org token).")
        res = self._run(
            ["api", f"/projects/{pid}/features/{fid}/", "--api", self.api_url],
            expect_json=True,
        )
        return dict(res.parsed_json or {})

    def evaluate_flags(
        self,
        environment_key: str,
        *,
        identifier: str | None = None,
    ) -> dict[str, Any]:
        env_k = _validate_safe_arg(environment_key, "environment_key")
        sdk_base = self.edge_api_url.removesuffix("/api/v1")
        args = ["evaluate", "-e", env_k, "--sdk-api-url", sdk_base, "--json"]
        if identifier:
            ident = _validate_safe_arg(identifier, "identifier", allow_at=True)
            args.extend(["--identity", ident])
        res = self._run(args, expect_json=True)
        return dict(res.parsed_json or {})

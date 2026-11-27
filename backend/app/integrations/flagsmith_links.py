"""Deep-link URL builders for the Flagsmith dashboard UI."""

from __future__ import annotations

from urllib.parse import urlencode

from app.core.config import get_settings


def _clean_base(base_url: str | None = None) -> str:
    raw = (base_url or get_settings().FLAGSMITH_UI_BASE_URL or "https://app.flagsmith.com").strip()
    return raw.rstrip("/")


def build_environment_url(
    project_id: int | str | None,
    environment_key: str | None,
    *,
    base_url: str | None = None,
) -> str | None:
    if not project_id or not environment_key:
        return None
    base = _clean_base(base_url)
    return f"{base}/project/{project_id}/environment/{environment_key}/features"


def build_feature_url(
    project_id: int | str | None,
    environment_key: str | None,
    feature_id: int | str | None,
    *,
    base_url: str | None = None,
) -> str | None:
    if not project_id or not environment_key or not feature_id:
        return None
    base = _clean_base(base_url)
    qs = urlencode({"feature": str(feature_id)})
    return f"{base}/project/{project_id}/environment/{environment_key}/features?{qs}"


def build_experiment_url(
    project_id: int | str | None,
    environment_key: str | None,
    experiment_id: int | str | None,
    *,
    base_url: str | None = None,
) -> str | None:
    if not project_id or not environment_key or not experiment_id:
        return None
    base = _clean_base(base_url)
    return f"{base}/project/{project_id}/environment/{environment_key}/experiments/{experiment_id}"


def build_segment_url(
    project_id: int | str | None,
    segment_id: int | str | None,
    *,
    base_url: str | None = None,
) -> str | None:
    if not project_id or not segment_id:
        return None
    base = _clean_base(base_url)
    return f"{base}/project/{project_id}/segments/{segment_id}"


def build_audit_log_url(
    project_id: int | str | None,
    *,
    base_url: str | None = None,
) -> str | None:
    if not project_id:
        return None
    base = _clean_base(base_url)
    return f"{base}/project/{project_id}/audit-log"

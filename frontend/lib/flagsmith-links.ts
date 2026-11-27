const DEFAULT_FLAGSMITH_UI_BASE = "https://app.flagsmith.com";

export function getFlagsmithUiBaseUrl(override?: string | null): string {
  const raw =
    override ??
    process.env.NEXT_PUBLIC_FLAGSMITH_UI_BASE_URL ??
    DEFAULT_FLAGSMITH_UI_BASE;
  return raw.trim().replace(/\/+$/, "") || DEFAULT_FLAGSMITH_UI_BASE;
}

export function buildFlagsmithEnvironmentUrl(
  projectId?: number | string | null,
  environmentKey?: string | null,
  baseUrl?: string | null
): string | null {
  if (!projectId || !environmentKey) return null;
  const base = getFlagsmithUiBaseUrl(baseUrl);
  return `${base}/project/${projectId}/environment/${environmentKey}/features`;
}

export function buildFlagsmithFeatureUrl(
  projectId?: number | string | null,
  environmentKey?: string | null,
  featureId?: number | string | null,
  baseUrl?: string | null
): string | null {
  if (!projectId || !environmentKey || !featureId) return null;
  const base = getFlagsmithUiBaseUrl(baseUrl);
  const qs = new URLSearchParams({ feature: String(featureId) }).toString();
  return `${base}/project/${projectId}/environment/${environmentKey}/features?${qs}`;
}

export function buildFlagsmithExperimentUrl(
  projectId?: number | string | null,
  environmentKey?: string | null,
  experimentId?: number | string | null,
  baseUrl?: string | null
): string | null {
  if (!projectId || !environmentKey || !experimentId) return null;
  const base = getFlagsmithUiBaseUrl(baseUrl);
  return `${base}/project/${projectId}/environment/${environmentKey}/experiments/${experimentId}`;
}

export function buildFlagsmithSegmentUrl(
  projectId?: number | string | null,
  segmentId?: number | string | null,
  baseUrl?: string | null
): string | null {
  if (!projectId || !segmentId) return null;
  const base = getFlagsmithUiBaseUrl(baseUrl);
  return `${base}/project/${projectId}/segments/${segmentId}`;
}

export function buildFlagsmithAuditLogUrl(
  projectId?: number | string | null,
  baseUrl?: string | null
): string | null {
  if (!projectId) return null;
  const base = getFlagsmithUiBaseUrl(baseUrl);
  return `${base}/project/${projectId}/audit-log`;
}

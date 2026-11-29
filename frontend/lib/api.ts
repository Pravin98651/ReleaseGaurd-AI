import type {
  AgentExecutionDetail,
  AgentExecutionOverview,
  AgentExecutionRecord,
  AgentExecutionStatus,
  AgentSession,
  AgentSpecialist,
  AgentTask,
  Approval,
  AuditLogEntry,
  AuthStatus,
  AuthTokenResponse,
  AuthUser,
  BranchInfo,
  CodeChange,
  CoordinatedReleasePlanRecord,
  DashboardSummary,
  DependencyGraphData,
  DependencyIntelligenceItem,
  EventsSummaryResponse,
  Experiment,
  ExperimentAnalysis,
  ExperimentRecommendation,
  FeatureFlag,
  FlagHealthResponse,
  GitHubInstallationRecord,
  GitHubWebhookEventRecord,
  IncidentInvestigationResult,
  IntegrationConnection,
  IntelligenceAnalysisRun,
  IntelligenceKnowledgeResponse,
  IntelligenceOverview,
  MutationOutcome,
  NotificationIntegrationSummary,
  OrganizationRecord,
  OrganizationReleaseOverview,
  OrganizationReleasePolicyRecord,
  PaginatedResponse,
  PolicyRecommendationRecord,
  PolicyReviewStatus,
  ProgressiveRolloutCreateInput,
  ProgressiveRolloutDetail,
  ProgressiveRolloutRecord,
  ProgressiveRolloutStatus,
  PullRequest,
  RecommendationAccuracyMetrics,
  RecommendationOutcomeRecord,
  ReleaseCreateInput,
  ReleaseDetail,
  ReleaseEvent,
  ReleaseFailurePattern,
  ReleaseReadinessReportRecord,
  ReleaseReadinessStatus,
  ReleaseRecord,
  ReleaseRiskAssessmentRecord,
  ReleaseStatus,
  ReleaseUpdateInput,
  ReleasesOverview,
  RepoScanResult,
  Repository,
  RepositoryHealthSnapshotRecord,
  RepositoryIntelligenceProfile,
  RiskAssessmentDetail,
  RiskLevel,
  RiskMitigation,
  RollbackOperation,
  RolloutDecision,
  RolloutHistoryEntry,
  RolloutStage,
  ShareableReportRecord,
  SystemHealth,
  WorkspaceSettings,
} from "@/types/releaseguard";

export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000"
).replace(/\/+$/, "");

export const DEMO_APP_URL = (
  process.env.NEXT_PUBLIC_DEMO_APP_URL || "http://localhost:3001"
).replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;
  code: string;
  details: Record<string, unknown> | null;
  requestId: string | null;
  retryable: boolean;
  timestamp: string | null;

  constructor(params: {
    status: number;
    code: string;
    message: string;
    details?: Record<string, unknown> | null;
    requestId?: string | null;
    retryable?: boolean;
    timestamp?: string | null;
  }) {
    super(params.message);
    this.name = "ApiError";
    this.status = params.status;
    this.code = params.code;
    this.details = params.details ?? null;
    this.requestId = params.requestId ?? null;
    this.retryable =
      params.retryable ??
      ([0, 408, 429, 502, 503, 504].includes(params.status));
    this.timestamp = params.timestamp ?? null;
  }
}

export function getErrorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    return err.code ? `[${err.code}] ${err.message}` : err.message;
  }
  if (err instanceof Error) return err.message;
  return "Unexpected network or server error";
}

function buildQuery(params?: Record<string, string | number | boolean | undefined | null>): string {
  if (!params) return "";
  const search = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") {
      search.set(k, String(v));
    }
  }
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

export const AUTH_TOKEN_STORAGE_KEY = "rg_auth_token";

export function getStoredAuthToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
}

export function setStoredAuthToken(token: string | null): void {
  if (typeof window === "undefined") return;
  const prev = window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
  if (token) {
    window.localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, token);
  } else {
    window.localStorage.removeItem(AUTH_TOKEN_STORAGE_KEY);
  }
  if ((prev ?? null) !== (token ?? null)) {
    window.dispatchEvent(new CustomEvent("rg:auth-changed"));
  }
}

async function requestJson<T>(
  path: string,
  init: RequestInit = {},
  timeoutMs = 30000
): Promise<{ status: number; data: T }> {
  const url = `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;
  const headers = new Headers(init.headers);
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const storedTok = getStoredAuthToken();
  if (storedTok && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${storedTok}`);
  }

  const controller = new AbortController();
  const externalSignal = init.signal;
  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort(externalSignal.reason);
    } else {
      externalSignal.addEventListener("abort", () => controller.abort(externalSignal.reason), {
        once: true,
      });
    }
  }
  const timer = setTimeout(() => controller.abort("timeout"), timeoutMs);

  let res: Response;
  try {
    res = await fetch(url, {
      ...init,
      headers,
      signal: controller.signal,
      credentials: "include",
      cache: "no-store",
    });
  } catch (networkErr) {
    if (controller.signal.aborted && controller.signal.reason === "timeout") {
      throw new ApiError({
        status: 408,
        code: "REQUEST_TIMEOUT",
        message: `Request to ReleaseGuard API timed out after ${Math.round(timeoutMs / 1000)}s.`,
        retryable: true,
      });
    }
    throw new ApiError({
      status: 0,
      code: "BACKEND_UNREACHABLE",
      message:
        networkErr instanceof Error
          ? `Cannot reach ReleaseGuard API (${API_BASE_URL}): ${networkErr.message}`
          : `Cannot reach ReleaseGuard API (${API_BASE_URL})`,
      retryable: true,
    });
  } finally {
    clearTimeout(timer);
  }

  const text = await res.text();
  let parsed: unknown = null;
  if (text) {
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = { raw: text };
    }
  }

  if (!res.ok) {
    if (res.status === 401 && !path.startsWith("/api/v1/auth/login")) {
      const hadToken = Boolean(getStoredAuthToken());
      setStoredAuthToken(null);
      if (hadToken && typeof window !== "undefined") {
        window.dispatchEvent(new CustomEvent("rg:refresh-status"));
      }
    }
    if (parsed && typeof parsed === "object" && "error" in parsed) {
      const errObj = (parsed as { error: Record<string, unknown> }).error;
      throw new ApiError({
        status: res.status,
        code: String(errObj?.code || `HTTP_${res.status}`),
        message: String(errObj?.message || res.statusText || "Request failed"),
        details: (errObj?.details as Record<string, unknown>) ?? null,
        requestId: errObj?.request_id ? String(errObj.request_id) : null,
        retryable:
          typeof errObj?.retryable === "boolean" ? errObj.retryable : undefined,
        timestamp: errObj?.timestamp ? String(errObj.timestamp) : null,
      });
    }
    if (parsed && typeof parsed === "object" && "detail" in parsed) {
      const detail = (parsed as { detail: unknown }).detail;
      throw new ApiError({
        status: res.status,
        code: `HTTP_${res.status}`,
        message: typeof detail === "string" ? detail : JSON.stringify(detail),
      });
    }
    throw new ApiError({
      status: res.status,
      code: `HTTP_${res.status}`,
      message: res.statusText || `HTTP ${res.status}`,
    });
  }

  return { status: res.status, data: parsed as T };
}

function normalizeList<T>(payload: PaginatedResponse<T> | T[]): PaginatedResponse<T> {
  if (Array.isArray(payload)) {
    return { items: payload, total: payload.length, limit: payload.length, offset: 0 };
  }
  return {
    items: Array.isArray(payload?.items) ? payload.items : [],
    total: typeof payload?.total === "number" ? payload.total : 0,
    limit: typeof payload?.limit === "number" ? payload.limit : 20,
    offset: typeof payload?.offset === "number" ? payload.offset : 0,
  };
}

function normalizeMutation<T>(status: number, payload: unknown): MutationOutcome<T> {
  if (payload && typeof payload === "object" && "execution_status" in payload) {
    return payload as MutationOutcome<T>;
  }
  if (status === 202 && payload && typeof payload === "object" && "approval" in payload) {
    return {
      execution_status: "approval_required",
      approval: (payload as { approval: Approval }).approval,
    };
  }
  return {
    execution_status: "executed",
    data: payload as T,
  };
}

// 1. System & Dashboard
export async function getSystemHealth(): Promise<SystemHealth> {
  const { data } = await requestJson<SystemHealth>("/health");
  return data;
}

export interface AgentGovernanceStatus {
  agent_enabled: boolean;
  halted: boolean;
  halted_reason?: string | null;
  category_b_requires_confirmation: boolean;
  governance_mode: string;
  source: string;
  checked_at: string;
  flag_states?: Record<string, unknown>;
  flagsmith_url?: string | null;
}

export async function getAgentGovernance(): Promise<AgentGovernanceStatus> {
  const { data } = await requestJson<AgentGovernanceStatus>("/api/v1/system/governance");
  return data;
}

export interface FlagsmithObservability {
  deployment_mode: "cloud" | "self_hosted" | string;
  project_id?: string | null;
  environment?: string | null;
  external_state_verified: boolean;
  management_api: {
    status: string;
    api_url: string;
    edge_api_url: string;
    last_error?: string | null;
  };
  cli: {
    status: string;
    cli_binary_found: boolean;
    cli_version?: string | null;
    auth_configured: boolean;
    api_url: string;
  };
  mcp: {
    status: string;
    enabled: boolean;
    mcp_url?: string | null;
    discovered_tool_count: number;
    last_error?: string | null;
  };
  last_successful_operation?: { event_action: string; created_at: string } | null;
  last_error?: { event_action: string; created_at: string } | null;
}

export async function getFlagsmithObservability(
  probeMcp = false
): Promise<FlagsmithObservability> {
  const { data } = await requestJson<FlagsmithObservability>(
    `/api/v1/system/integrations/flagsmith/observability?probe_mcp=${probeMcp}`
  );
  return data;
}

export interface FlagsmithAuditEntry {
  id: number | string | null;
  created_date: string | null;
  log: string;
  author_name: string;
  environment_name?: string | null;
  related_object_type?: string | null;
  related_object_id?: number | string | null;
  source: "flagsmith";
  evidence_level: "OBSERVED";
}

export interface FlagsmithAuditResponse {
  available: boolean;
  error?: string | null;
  items: FlagsmithAuditEntry[];
  total: number;
  page: number;
  page_size: number;
  has_next: boolean;
  source: "flagsmith";
  evidence_level: "OBSERVED";
  flagsmith_url?: string | null;
}

export async function listFlagsmithAuditLogs(params?: {
  flag_id?: string;
  environment_key?: string;
  page?: number;
  page_size?: number;
}): Promise<FlagsmithAuditResponse> {
  const qs = buildQuery(params);
  const { data } = await requestJson<FlagsmithAuditResponse>(`/api/v1/audit-logs/flagsmith${qs}`);
  return data;
}

export async function confirmFlagsmithAuditEntry(params: {
  feature_id?: string | number;
  flag_key?: string;
  environment_name?: string;
  around_iso?: string;
}): Promise<{
  available: boolean;
  matched: boolean;
  entry: FlagsmithAuditEntry | null;
  message: string;
  source: "flagsmith";
  evidence_level: "OBSERVED";
}> {
  const qs = buildQuery(params);
  const { data } = await requestJson<{
    available: boolean;
    matched: boolean;
    entry: FlagsmithAuditEntry | null;
    message: string;
    source: "flagsmith";
    evidence_level: "OBSERVED";
  }>(`/api/v1/audit-logs/flagsmith/confirm${qs}`);
  return data;
}

export async function getDashboardSummary(): Promise<DashboardSummary> {
  const { data } = await requestJson<DashboardSummary>("/api/v1/dashboard/summary");
  return data;
}

// 2. Settings & Integrations
export async function getWorkspaceSettings(): Promise<WorkspaceSettings> {
  const { data } = await requestJson<WorkspaceSettings>("/api/v1/settings");
  return data;
}

export async function updateWorkspaceSettings(
  patch: Partial<
    Pick<
      WorkspaceSettings,
      | "category_b_requires_confirmation"
      | "approval_ttl_seconds"
      | "gemini_model"
      | "default_guardrails"
      | "health_thresholds"
    >
  >
): Promise<WorkspaceSettings> {
  const { data } = await requestJson<WorkspaceSettings>("/api/v1/settings", {
    method: "PATCH",
    body: JSON.stringify(patch),
  });
  return data;
}

export async function listIntegrations(): Promise<IntegrationConnection[]> {
  const { data } = await requestJson<IntegrationConnection[] | PaginatedResponse<IntegrationConnection>>(
    "/api/v1/integrations"
  );
  return Array.isArray(data) ? data : data.items ?? [];
}

export async function startGithubOAuth(includePrivate = false): Promise<{
  authorize_url: string;
  state: string;
}> {
  const { data } = await requestJson<{ authorize_url: string; state: string }>(
    `/api/v1/integrations/github/oauth/start${buildQuery({ include_private: includePrivate })}`
  );
  return data;
}

export async function completeGithubOAuthCallback(body: {
  code: string;
  state: string;
}): Promise<IntegrationConnection> {
  const { data } = await requestJson<IntegrationConnection>(
    "/api/v1/integrations/github/oauth/callback",
    {
      method: "POST",
      body: JSON.stringify(body),
    }
  );
  return data;
}

export async function connectGithubPat(body: {
  token: string;
  account_label?: string;
}): Promise<IntegrationConnection> {
  const { data } = await requestJson<IntegrationConnection>("/api/v1/integrations/github/pat", {
    method: "POST",
    body: JSON.stringify(body),
  });
  return data;
}

export async function connectFlagsmith(body: {
  org_token: string;
  project_id: number;
  environment_keys: Record<string, string>;
}): Promise<IntegrationConnection> {
  const { data } = await requestJson<IntegrationConnection>("/api/v1/integrations/flagsmith", {
    method: "POST",
    body: JSON.stringify(body),
  });
  return data;
}

export async function probeFlagsmithCapability(body?: {
  environment_key?: string;
}): Promise<{
  analytics_mode: string;
  probed_at?: string;
  details?: Record<string, unknown>;
  message?: string;
}> {
  const { data } = await requestJson<{
    analytics_mode: string;
    probed_at?: string;
    details?: Record<string, unknown>;
    message?: string;
  }>("/api/v1/integrations/flagsmith/probe", {
    method: "POST",
    body: JSON.stringify(body ?? {}),
  });
  return data;
}

export async function disconnectIntegration(provider: string): Promise<void> {
  await requestJson<unknown>(`/api/v1/integrations/${encodeURIComponent(provider)}`, {
    method: "DELETE",
  });
}

// 3. Repositories & Pull Requests
export async function listRepositories(params?: {
  limit?: number;
  offset?: number;
}): Promise<PaginatedResponse<Repository>> {
  const { data } = await requestJson<PaginatedResponse<Repository> | Repository[]>(
    `/api/v1/repositories${buildQuery(params)}`
  );
  return normalizeList(data);
}

export async function connectRepository(body: {
  owner: string;
  name: string;
  flagsmith_project_id?: number | null;
}): Promise<Repository> {
  const { data } = await requestJson<Repository>("/api/v1/repositories", {
    method: "POST",
    body: JSON.stringify(body),
  });
  return data;
}

export async function syncRepositories(): Promise<{
  synced_count?: number;
  repositories?: Repository[];
  items?: Repository[];
}> {
  const { data } = await requestJson<{
    synced_count?: number;
    repositories?: Repository[];
    items?: Repository[];
  }>("/api/v1/repositories/sync", { method: "POST" });
  return data;
}

export async function listRepositoryBranches(repoId: string): Promise<BranchInfo[]> {
  const { data } = await requestJson<BranchInfo[] | { branches?: BranchInfo[]; items?: BranchInfo[] }>(
    `/api/v1/repositories/${repoId}/branches`
  );
  if (Array.isArray(data)) return data;
  return data.branches ?? data.items ?? [];
}

export async function scanRepositoryFlags(repoId: string): Promise<RepoScanResult> {
  const { data } = await requestJson<RepoScanResult>(
    `/api/v1/repositories/${repoId}/scan-flags`,
    { method: "POST" }
  );
  return data;
}

export async function listPullRequests(params?: {
  repository_id?: string;
  state?: string;
  risk_level?: string;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResponse<PullRequest>> {
  const { data } = await requestJson<PaginatedResponse<PullRequest> | PullRequest[]>(
    `/api/v1/pull-requests${buildQuery(params)}`
  );
  return normalizeList(data);
}

export async function syncRepoPullRequests(repoId: string): Promise<{
  synced_count?: number;
  items?: PullRequest[];
}> {
  const { data } = await requestJson<{ synced_count?: number; items?: PullRequest[] }>(
    `/api/v1/repositories/${repoId}/pull-requests/sync`,
    { method: "POST" }
  );
  return data;
}

export async function getPullRequest(prId: string): Promise<PullRequest> {
  const { data } = await requestJson<PullRequest>(`/api/v1/pull-requests/${prId}`);
  return data;
}

export async function analyzePullRequest(prId: string): Promise<PullRequest> {
  const { data } = await requestJson<
    PullRequest | { pull_request: PullRequest; static_signals?: string[] }
  >(`/api/v1/pull-requests/${prId}/analyze`, {
    method: "POST",
  });
  if (data && typeof data === "object" && "pull_request" in data) {
    return data.pull_request;
  }
  return data;
}

export async function generatePrPatch(
  prId: string,
  body: {
    flag_key: string;
    flag_type?: "STANDARD" | "MULTIVARIATE";
    target_files?: string[];
  }
): Promise<CodeChange> {
  const { data } = await requestJson<CodeChange>(`/api/v1/pull-requests/${prId}/generate-patch`, {
    method: "POST",
    body: JSON.stringify(body),
  });
  return data;
}

export async function validateCodeChange(changeId: string): Promise<CodeChange> {
  const { data } = await requestJson<CodeChange>(`/api/v1/code-changes/${changeId}/validate`, {
    method: "POST",
  });
  return data;
}

export async function createDraftPrFromCodeChange(
  changeId: string,
  body?: { base_branch?: string; pr_title?: string; pr_body?: string }
): Promise<MutationOutcome<CodeChange>> {
  const { status, data } = await requestJson<unknown>(
    `/api/v1/code-changes/${changeId}/create-draft-pr`,
    {
      method: "POST",
      body: JSON.stringify(body ?? {}),
    }
  );
  return normalizeMutation<CodeChange>(status, data);
}

// 4. Agent Workspace
export async function listAgentSessions(): Promise<AgentSession[]> {
  const { data } = await requestJson<AgentSession[] | PaginatedResponse<AgentSession>>(
    "/api/v1/agent/sessions"
  );
  return Array.isArray(data) ? data : data.items ?? [];
}

export async function createAgentSession(body: {
  title?: string;
  context_scope?: {
    repository_id?: string | null;
    pull_request_id?: string | null;
    flagsmith_project_id?: number | null;
    environment?: string | null;
  };
}): Promise<AgentSession> {
  const { data } = await requestJson<AgentSession>("/api/v1/agent/sessions", {
    method: "POST",
    body: JSON.stringify(body),
  });
  return data;
}

export async function getAgentSession(sessionId: string): Promise<AgentSession> {
  const { data } = await requestJson<AgentSession>(`/api/v1/agent/sessions/${sessionId}`);
  return data;
}

export async function sendAgentMessage(
  sessionId: string,
  body: {
    content: string;
    specialist_hint?: AgentSpecialist;
  }
): Promise<{ task_id: string; session_id: string; stream_url: string }> {
  const { data } = await requestJson<{
    task_id: string;
    session_id: string;
    stream_url: string;
  }>(`/api/v1/agent/sessions/${sessionId}/messages`, {
    method: "POST",
    body: JSON.stringify(body),
  });
  return data;
}

export async function getAgentTask(taskId: string, afterSeq?: number): Promise<AgentTask> {
  const { data } = await requestJson<AgentTask>(
    `/api/v1/agent/tasks/${taskId}${buildQuery({ after_seq: afterSeq })}`
  );
  return data;
}

export async function cancelAgentTask(taskId: string): Promise<AgentTask> {
  const { data } = await requestJson<AgentTask>(`/api/v1/agent/tasks/${taskId}/cancel`, {
    method: "POST",
  });
  return data;
}

// 5. Feature Flags & Releases
export async function listFeatureFlags(params?: {
  project_id?: number;
  environment?: string;
  search?: string;
  health_issue?: string;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResponse<FeatureFlag>> {
  const { data } = await requestJson<PaginatedResponse<FeatureFlag> | FeatureFlag[]>(
    `/api/v1/feature-flags${buildQuery(params)}`
  );
  return normalizeList(data);
}

export async function syncFeatureFlags(): Promise<{
  synced_count?: number;
  items?: FeatureFlag[];
}> {
  const { data } = await requestJson<{ synced_count?: number; items?: FeatureFlag[] }>(
    "/api/v1/feature-flags/sync",
    { method: "POST" }
  );
  return data;
}

export async function createFeatureFlag(body: {
  project_id?: number;
  key: string;
  description?: string;
  flag_type: "STANDARD" | "MULTIVARIATE";
  initial_value?: string;
  mv_options?: Array<{ value: string; default_percentage_allocation: number }>;
}): Promise<MutationOutcome<FeatureFlag>> {
  const { status, data } = await requestJson<unknown>("/api/v1/feature-flags", {
    method: "POST",
    body: JSON.stringify(body),
  });
  return normalizeMutation<FeatureFlag>(status, data);
}

export async function runFlagNlCommand(body: {
  command: string;
  project_id?: number;
  environment?: string;
}): Promise<MutationOutcome<Record<string, unknown>>> {
  const { status, data } = await requestJson<unknown>("/api/v1/feature-flags/nl-command", {
    method: "POST",
    body: JSON.stringify({
      command: body.command,
      project_id: body.project_id,
      environment_name: body.environment,
    }),
  });
  return normalizeMutation(status, data);
}

export async function toggleFeatureFlag(
  flagId: string,
  body: { environment_name: string; enabled: boolean; reason?: string }
): Promise<MutationOutcome<FeatureFlag>> {
  const { status, data } = await requestJson<unknown>(
    `/api/v1/feature-flags/${flagId}/toggle`,
    {
      method: "POST",
      body: JSON.stringify(body),
    }
  );
  return normalizeMutation<FeatureFlag>(status, data);
}

export async function rolloutFeatureFlag(
  flagId: string,
  body: {
    environment_name: string;
    target_percentage: RolloutStage;
    strategy?: "percentage_split_segment" | "multivariate";
    variation_key?: string;
    reason?: string;
  }
): Promise<MutationOutcome<FeatureFlag>> {
  const { status, data } = await requestJson<unknown>(
    `/api/v1/feature-flags/${flagId}/rollout`,
    {
      method: "POST",
      body: JSON.stringify(body),
    }
  );
  return normalizeMutation<FeatureFlag>(status, data);
}

export async function rollbackFeatureFlag(
  flagId: string,
  body: { environment_name: string; reason: string }
): Promise<MutationOutcome<FeatureFlag>> {
  const { status, data } = await requestJson<unknown>(
    `/api/v1/feature-flags/${flagId}/rollback`,
    {
      method: "POST",
      body: JSON.stringify(body),
    }
  );
  return normalizeMutation<FeatureFlag>(status, data);
}

export async function getReleasesOverview(): Promise<ReleasesOverview> {
  const { data } = await requestJson<ReleasesOverview>("/api/v1/releases/overview");
  return data;
}

export async function investigateReleaseIncident(body: {
  flag_key?: string;
  environment_name: string;
  window_minutes?: number;
}): Promise<IncidentInvestigationResult> {
  const { data } = await requestJson<IncidentInvestigationResult>("/api/v1/releases/investigate", {
    method: "POST",
    body: JSON.stringify(body),
  });
  return data;
}

export async function listReleases(params?: {
  q?: string;
  status?: ReleaseStatus;
  readiness_status?: ReleaseReadinessStatus;
  environment?: string;
  repository_id?: string;
  risk_level?: RiskLevel;
  sort_by?: string;
  sort_dir?: "asc" | "desc";
  limit?: number;
  offset?: number;
}): Promise<PaginatedResponse<ReleaseRecord>> {
  const { data } = await requestJson<PaginatedResponse<ReleaseRecord>>(
    `/api/v1/releases${buildQuery(params)}`,
  );
  return data;
}

export async function createRelease(body: ReleaseCreateInput): Promise<ReleaseDetail> {
  const { data } = await requestJson<ReleaseDetail>("/api/v1/releases", {
    method: "POST",
    body: JSON.stringify(body),
  });
  return data;
}

export async function getReleaseDetail(releaseId: string): Promise<ReleaseDetail> {
  const { data } = await requestJson<ReleaseDetail>(`/api/v1/releases/${releaseId}`);
  return data;
}

export async function updateRelease(
  releaseId: string,
  body: ReleaseUpdateInput,
): Promise<ReleaseDetail> {
  const { data } = await requestJson<ReleaseDetail>(`/api/v1/releases/${releaseId}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
  return data;
}

export async function analyzeRelease(releaseId: string): Promise<ReleaseDetail> {
  const { data } = await requestJson<ReleaseDetail>(`/api/v1/releases/${releaseId}/analyze`, {
    method: "POST",
  });
  return data;
}

export async function validateRelease(releaseId: string): Promise<ReleaseDetail> {
  const { data } = await requestJson<ReleaseDetail>(`/api/v1/releases/${releaseId}/validate`, {
    method: "POST",
  });
  return data;
}

export async function evaluateReleaseReadiness(releaseId: string): Promise<ReleaseDetail> {
  const { data } = await requestJson<ReleaseDetail>(
    `/api/v1/releases/${releaseId}/readiness/evaluate`,
    { method: "POST" },
  );
  return data;
}

export async function getReleaseTimeline(
  releaseId: string,
  params?: { event_type?: string; limit?: number },
): Promise<ReleaseEvent[]> {
  const { data } = await requestJson<ReleaseEvent[]>(
    `/api/v1/releases/${releaseId}/timeline${buildQuery(params)}`,
  );
  return data;
}

export async function pauseRelease(
  releaseId: string,
  body?: { expected_version?: number; reason?: string },
): Promise<ReleaseDetail> {
  const { data } = await requestJson<ReleaseDetail>(`/api/v1/releases/${releaseId}/pause`, {
    method: "POST",
    body: JSON.stringify(body ?? {}),
  });
  return data;
}

export async function resumeRelease(
  releaseId: string,
  body?: { expected_version?: number },
): Promise<ReleaseDetail> {
  const { data } = await requestJson<ReleaseDetail>(`/api/v1/releases/${releaseId}/resume`, {
    method: "POST",
    body: JSON.stringify(body ?? {}),
  });
  return data;
}

export async function retryRelease(
  releaseId: string,
  body?: { expected_version?: number },
): Promise<ReleaseDetail> {
  const { data } = await requestJson<ReleaseDetail>(`/api/v1/releases/${releaseId}/retry`, {
    method: "POST",
    body: JSON.stringify(body ?? {}),
  });
  return data;
}

export async function cancelRelease(
  releaseId: string,
  body?: { expected_version?: number; reason?: string },
): Promise<ReleaseDetail> {
  const { data } = await requestJson<ReleaseDetail>(`/api/v1/releases/${releaseId}/cancel`, {
    method: "POST",
    body: JSON.stringify(body ?? {}),
  });
  return data;
}

export async function requestReleaseApproval(
  releaseId: string,
  rationale?: string,
): Promise<Approval> {
  const { data } = await requestJson<Approval>(
    `/api/v1/releases/${releaseId}/approval-request`,
    {
      method: "POST",
      body: JSON.stringify({ rationale }),
    },
  );
  return data;
}

export function getReleaseReportExportUrl(releaseId: string): string {
  return `${API_BASE_URL}/api/v1/releases/${releaseId}/report/export`;
}

export async function getExecutionOverview(): Promise<AgentExecutionOverview> {
  const { data } = await requestJson<AgentExecutionOverview>("/api/v1/agent-executions/overview");
  return data;
}

export async function listAgentExecutions(params?: {
  q?: string;
  agent_type?: string;
  status?: AgentExecutionStatus;
  repository_id?: string;
  release_id?: string;
  failed_only?: boolean;
  scheduled_only?: boolean;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResponse<AgentExecutionRecord>> {
  const { data } = await requestJson<PaginatedResponse<AgentExecutionRecord>>(
    `/api/v1/agent-executions${buildQuery(params)}`,
  );
  return data;
}

export async function createAgentExecution(body: {
  agent_type?: string;
  agent_name?: string;
  task_name: string;
  task_description?: string;
  repository_id?: string;
  pull_request_id?: string;
  release_id?: string;
  start_immediately?: boolean;
}): Promise<AgentExecutionDetail> {
  const { data } = await requestJson<AgentExecutionDetail>("/api/v1/agent-executions", {
    method: "POST",
    body: JSON.stringify(body),
  });
  return data;
}

export async function getAgentExecutionDetail(executionId: string): Promise<AgentExecutionDetail> {
  const { data } = await requestJson<AgentExecutionDetail>(
    `/api/v1/agent-executions/${executionId}`,
  );
  return data;
}

export async function pauseAgentExecution(
  executionId: string,
  body?: { expected_version?: number; reason?: string },
): Promise<AgentExecutionDetail> {
  const { data } = await requestJson<AgentExecutionDetail>(
    `/api/v1/agent-executions/${executionId}/pause`,
    { method: "POST", body: JSON.stringify(body ?? {}) },
  );
  return data;
}

export async function resumeAgentExecution(
  executionId: string,
  body?: { expected_version?: number },
): Promise<AgentExecutionDetail> {
  const { data } = await requestJson<AgentExecutionDetail>(
    `/api/v1/agent-executions/${executionId}/resume`,
    { method: "POST", body: JSON.stringify(body ?? {}) },
  );
  return data;
}

export async function cancelAgentExecution(
  executionId: string,
  body?: { expected_version?: number; reason?: string },
): Promise<AgentExecutionDetail> {
  const { data } = await requestJson<AgentExecutionDetail>(
    `/api/v1/agent-executions/${executionId}/cancel`,
    { method: "POST", body: JSON.stringify(body ?? {}) },
  );
  return data;
}

export async function retryAgentExecution(
  executionId: string,
  body?: { expected_version?: number },
): Promise<AgentExecutionDetail> {
  const { data } = await requestJson<AgentExecutionDetail>(
    `/api/v1/agent-executions/${executionId}/retry`,
    { method: "POST", body: JSON.stringify(body ?? {}) },
  );
  return data;
}

export async function listRiskAssessments(params?: {
  release_id?: string;
  pull_request_id?: string;
  repository_id?: string;
  current_only?: boolean;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResponse<ReleaseRiskAssessmentRecord>> {
  const { data } = await requestJson<PaginatedResponse<ReleaseRiskAssessmentRecord>>(
    `/api/v1/risk-assessments${buildQuery(params)}`,
  );
  return data;
}

export async function createRiskAssessment(body: {
  release_id?: string;
  pull_request_id?: string;
  repository_id?: string;
  target_environment?: string;
}): Promise<RiskAssessmentDetail> {
  const { data } = await requestJson<RiskAssessmentDetail>("/api/v1/risk-assessments", {
    method: "POST",
    body: JSON.stringify(body),
  });
  return data;
}

export async function getRiskAssessmentDetail(assessmentId: string): Promise<RiskAssessmentDetail> {
  const { data } = await requestJson<RiskAssessmentDetail>(
    `/api/v1/risk-assessments/${assessmentId}`,
  );
  return data;
}

export async function reanalyzeRiskAssessment(assessmentId: string): Promise<RiskAssessmentDetail> {
  const { data } = await requestJson<RiskAssessmentDetail>(
    `/api/v1/risk-assessments/${assessmentId}/reanalyze`,
    { method: "POST" },
  );
  return data;
}

export async function updateRiskMitigation(
  assessmentId: string,
  mitigationId: string,
  body: { status?: string; verification_evidence?: string },
): Promise<RiskMitigation> {
  const { data } = await requestJson<RiskMitigation>(
    `/api/v1/risk-assessments/${assessmentId}/mitigations/${mitigationId}`,
    { method: "PATCH", body: JSON.stringify(body) },
  );
  return data;
}

export async function verifyRiskMitigation(
  assessmentId: string,
  mitigationId: string,
  verification_evidence?: string,
): Promise<RiskMitigation> {
  const { data } = await requestJson<RiskMitigation>(
    `/api/v1/risk-assessments/${assessmentId}/mitigations/${mitigationId}/verify`,
    { method: "POST", body: JSON.stringify({ verification_evidence }) },
  );
  return data;
}

function normalizeHealthFlagItems(rawList: unknown[]): FeatureFlag[] {
  return rawList.map((raw) => {
    const obj = raw as Record<string, unknown>;
    if ("id" in obj && typeof obj.id === "string") {
      return obj as unknown as FeatureFlag;
    }
    const flagId = String(obj.flag_id ?? "");
    return {
      id: flagId,
      flagsmith_feature_id: null,
      flagsmith_project_id: 0,
      repository_id: null,
      key: String(obj.key ?? ""),
      description: null,
      flag_type: String(obj.flag_type ?? "STANDARD"),
      is_archived: false,
      env_states: {},
      mv_options: [],
      code_references: [],
      health_score: Number(obj.health_score ?? 100),
      health_issues: Array.isArray(obj.health_issues)
        ? (obj.health_issues as FeatureFlag["health_issues"])
        : [],
      last_synced_at: null,
      last_health_scan_at: (obj.last_health_scan_at as string | null) ?? null,
      flagsmith_created_at: null,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };
  });
}

// 6. Flag Health
export async function getFlagHealth(params?: {
  issue_type?: string;
}): Promise<FlagHealthResponse> {
  const { data } = await requestJson<Record<string, unknown> | unknown[]>(
    `/api/v1/flag-health${buildQuery(params)}`
  );
  if (Array.isArray(data)) {
    const items = normalizeHealthFlagItems(data);
    const avg =
      items.length > 0
        ? Math.round(items.reduce((s, f) => s + f.health_score, 0) / items.length)
        : 100;
    return { items, average_health_score: avg, total_flags: items.length };
  }
  const rawItems = Array.isArray(data.items)
    ? data.items
    : Array.isArray(data.flags)
      ? data.flags
      : [];
  const items = normalizeHealthFlagItems(rawItems);
  return {
    items,
    average_health_score:
      typeof data.average_health_score === "number"
        ? data.average_health_score
        : undefined,
    total_flags:
      typeof data.total_flags === "number"
        ? data.total_flags
        : typeof data.flags_scanned === "number"
          ? data.flags_scanned
          : items.length,
    unhealthy_count:
      typeof data.unhealthy_count === "number"
        ? data.unhealthy_count
        : typeof data.unhealthy_flags === "number"
          ? data.unhealthy_flags
          : undefined,
    detector_counts:
      (data.detector_counts as Record<string, number> | undefined) ??
      (data.issues_by_type as Record<string, number> | undefined),
  };
}

export async function scanFlagHealth(body?: {
  project_id?: number;
  repository_id?: string;
}): Promise<FlagHealthResponse & { scanned_count?: number }> {
  const { data } = await requestJson<Record<string, unknown>>(
    "/api/v1/flag-health/scan",
    {
      method: "POST",
      body: JSON.stringify(body ?? {}),
    }
  );
  const rawItems = Array.isArray(data.items)
    ? data.items
    : Array.isArray(data.flags)
      ? data.flags
      : [];
  const items = normalizeHealthFlagItems(rawItems);
  return {
    items,
    average_health_score:
      typeof data.average_health_score === "number"
        ? data.average_health_score
        : undefined,
    total_flags:
      typeof data.flags_scanned === "number" ? data.flags_scanned : items.length,
    scanned_count:
      typeof data.flags_scanned === "number"
        ? data.flags_scanned
        : typeof data.scanned_count === "number"
          ? data.scanned_count
          : items.length,
    unhealthy_count:
      typeof data.unhealthy_flags === "number" ? data.unhealthy_flags : undefined,
    detector_counts:
      (data.issues_by_type as Record<string, number> | undefined) ??
      (data.detector_counts as Record<string, number> | undefined),
  };
}

export async function generateCleanupPr(
  flagId: string,
  body: {
    repository_id: string;
    keep_branch?: "enabled" | "disabled";
    open_draft_pr?: boolean;
  }
): Promise<MutationOutcome<CodeChange>> {
  const { status, data } = await requestJson<unknown>(
    `/api/v1/flag-health/${flagId}/cleanup-pr`,
    {
      method: "POST",
      body: JSON.stringify(body),
    }
  );
  return normalizeMutation<CodeChange>(status, data);
}

export async function requestFlagDelete(
  flagId: string,
  body?: { action?: "archive" | "delete"; environment_name?: string; reason?: string }
): Promise<MutationOutcome<Record<string, unknown>>> {
  const { status, data } = await requestJson<unknown>(
    `/api/v1/flag-health/${flagId}/request-delete`,
    {
      method: "POST",
      body: JSON.stringify(body ?? { action: "archive", reason: "Requested via Flag Health Monitor" }),
    }
  );
  return normalizeMutation(status, data);
}

// 7. Experiments & Events
export async function listExperiments(): Promise<PaginatedResponse<Experiment>> {
  const { data } = await requestJson<PaginatedResponse<Experiment> | Experiment[]>(
    "/api/v1/experiments"
  );
  return normalizeList(data);
}

export async function planExperiment(body: {
  prompt: string;
  feature_flag_id?: string;
  environment_name?: string;
}): Promise<Experiment> {
  const { data } = await requestJson<Experiment>("/api/v1/experiments/plan", {
    method: "POST",
    body: JSON.stringify(body),
  });
  return data;
}

export async function activateExperiment(
  expId: string,
  body: { environment_name: string }
): Promise<MutationOutcome<Experiment>> {
  const { status, data } = await requestJson<unknown>(`/api/v1/experiments/${expId}/activate`, {
    method: "POST",
    body: JSON.stringify(body),
  });
  return normalizeMutation<Experiment>(status, data);
}

export async function stopExperiment(
  expId: string,
  body?: { reason?: string; outcome?: string }
): Promise<MutationOutcome<Experiment>> {
  const { status, data } = await requestJson<unknown>(`/api/v1/experiments/${expId}/stop`, {
    method: "POST",
    body: JSON.stringify(body ?? {}),
  });
  return normalizeMutation<Experiment>(status, data);
}

export async function promoteExperimentWinner(
  expId: string,
  winningVariation?: string
): Promise<MutationOutcome<Experiment>> {
  const qs = winningVariation
    ? `?winning_variation=${encodeURIComponent(winningVariation)}`
    : "";
  const { status, data } = await requestJson<unknown>(
    `/api/v1/experiments/${expId}/promote-winner${qs}`,
    {
      method: "POST",
    }
  );
  return normalizeMutation<Experiment>(status, data);
}

export async function getFlagsmithCommandCenter(): Promise<Record<string, unknown>> {
  const { data } = await requestJson<Record<string, unknown>>(
    "/api/v1/flagsmith/command-center"
  );
  return data;
}

export async function provisionFlagsmithCatalog(body?: {
  keys?: string[];
  include_targeting_segments?: boolean;
}): Promise<Record<string, unknown>> {
  const { data } = await requestJson<Record<string, unknown>>(
    "/api/v1/flagsmith/catalog/provision",
    {
      method: "POST",
      body: JSON.stringify(body ?? { include_targeting_segments: true }),
    }
  );
  return data;
}

export async function explainFlagsmithIdentity(body: {
  environment_name: string;
  identifier: string;
  traits: Record<string, unknown>;
}): Promise<Record<string, unknown>> {
  const { data } = await requestJson<Record<string, unknown>>(
    "/api/v1/flagsmith/identities/explain",
    {
      method: "POST",
      body: JSON.stringify(body),
    }
  );
  return data;
}

export async function runFlagsmithTestHarness(
  expId: string,
  body?: { identities_per_arm?: number }
): Promise<Record<string, unknown>> {
  const { data } = await requestJson<Record<string, unknown>>(
    `/api/v1/flagsmith/experiments/${expId}/run-test-harness`,
    {
      method: "POST",
      body: JSON.stringify(body ?? { identities_per_arm: 25 }),
    }
  );
  return data;
}

export async function refreshFlagsmithExperimentResults(
  expId: string
): Promise<Record<string, unknown>> {
  const { data } = await requestJson<Record<string, unknown>>(
    `/api/v1/experiments/${expId}/refresh-flagsmith-results`,
    { method: "POST" }
  );
  return data;
}

export async function getExperimentAnalysis(expId: string): Promise<ExperimentAnalysis> {
  const { data } = await requestJson<ExperimentAnalysis>(`/api/v1/experiments/${expId}/analysis`);
  return data;
}

export async function getExperimentRecommendation(
  expId: string
): Promise<ExperimentRecommendation> {
  const { data } = await requestJson<ExperimentRecommendation>(
    `/api/v1/experiments/${expId}/recommendation`
  );
  return data;
}

export async function getEventsSummary(params?: {
  flag_key?: string;
  environment_name?: string;
  experiment_id?: string;
  window_minutes?: number;
}): Promise<EventsSummaryResponse> {
  const { data } = await requestJson<EventsSummaryResponse>(
    `/api/v1/events/summary${buildQuery(params)}`
  );
  return data;
}

// 8. Approvals, Rollout History & Audit Logs
export async function listApprovals(params?: {
  status?: string;
  policy_category?: string;
  environment_name?: string;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResponse<Approval>> {
  const { data } = await requestJson<PaginatedResponse<Approval> | Approval[]>(
    `/api/v1/approvals${buildQuery(params)}`
  );
  return normalizeList(data);
}

export async function getApproval(approvalId: string): Promise<Approval> {
  const { data } = await requestJson<Approval>(`/api/v1/approvals/${approvalId}`);
  return data;
}

export async function approveAction(
  approvalId: string,
  body?: { comment?: string }
): Promise<Approval> {
  const { data } = await requestJson<Approval | { approval: Approval }>(
    `/api/v1/approvals/${approvalId}/approve`,
    {
      method: "POST",
      body: JSON.stringify(body ?? {}),
    }
  );
  return data && typeof data === "object" && "approval" in data ? data.approval : data;
}

export async function rejectAction(
  approvalId: string,
  body: { comment: string }
): Promise<Approval> {
  const { data } = await requestJson<Approval | { approval: Approval }>(
    `/api/v1/approvals/${approvalId}/reject`,
    {
      method: "POST",
      body: JSON.stringify(body),
    }
  );
  return data && typeof data === "object" && "approval" in data ? data.approval : data;
}

export async function listAuditLogs(params?: {
  policy_category?: string;
  event_action?: string;
  resource_type?: string;
  status?: string;
  from?: string;
  to?: string;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResponse<AuditLogEntry>> {
  const { data } = await requestJson<PaginatedResponse<AuditLogEntry> | AuditLogEntry[]>(
    `/api/v1/audit-logs${buildQuery(params)}`
  );
  return normalizeList(data);
}

export function getAuditLogsExportUrl(params: {
  format: "json" | "csv";
  policy_category?: string;
  event_action?: string;
  resource_type?: string;
  status?: string;
  from?: string;
  to?: string;
}): string {
  return `${API_BASE_URL}/api/v1/audit-logs/export${buildQuery(params)}`;
}

export async function downloadAuthenticatedExport(
  pathOrUrl: string,
  defaultFilename: string
): Promise<void> {
  const url = pathOrUrl.startsWith("http://") || pathOrUrl.startsWith("https://")
    ? pathOrUrl
    : `${API_BASE_URL}${pathOrUrl.startsWith("/") ? pathOrUrl : `/${pathOrUrl}`}`;
  const headers = new Headers();
  const tok = getStoredAuthToken();
  if (tok) {
    headers.set("Authorization", `Bearer ${tok}`);
  }
  const res = await fetch(url, { headers, credentials: "include", cache: "no-store" });
  if (!res.ok) {
    throw new ApiError({
      status: res.status,
      code: `HTTP_${res.status}`,
      message: `Export failed with HTTP ${res.status}`,
    });
  }
  const blob = await res.blob();
  const disposition = res.headers.get("Content-Disposition") || "";
  const match = /filename="?([^"]+)"?/i.exec(disposition);
  const filename = match?.[1] || defaultFilename;
  const objectUrl = window.URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.URL.revokeObjectURL(objectUrl);
}

export async function getAuthStatus(): Promise<AuthStatus> {
  const { data } = await requestJson<AuthStatus>("/api/v1/auth/status");
  return data;
}

export async function loginWithPassword(payload: {
  email: string;
  password: string;
}): Promise<AuthTokenResponse> {
  const { data } = await requestJson<AuthTokenResponse>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  setStoredAuthToken(data.access_token);
  return data;
}

export async function logoutSession(): Promise<void> {
  try {
    await requestJson("/api/v1/auth/logout", { method: "POST" });
  } finally {
    setStoredAuthToken(null);
  }
}

export async function startGithubAuthLogin(): Promise<{
  authorize_url: string;
  state: string;
}> {
  const { data } = await requestJson<{ authorize_url: string; state: string }>(
    "/api/v1/auth/github/start"
  );
  return data;
}

export async function completeGithubAuthCallback(payload: {
  code: string;
  state: string;
}): Promise<AuthTokenResponse> {
  const { data } = await requestJson<AuthTokenResponse>("/api/v1/auth/github/callback", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  setStoredAuthToken(data.access_token);
  return data;
}

export async function listWorkspaceUsers(): Promise<AuthUser[]> {
  const { data } = await requestJson<AuthUser[]>("/api/v1/auth/users");
  return data;
}

export async function createWorkspaceUser(payload: {
  email: string;
  display_name: string;
  password: string;
  role: string;
}): Promise<AuthUser> {
  const { data } = await requestJson<AuthUser>("/api/v1/auth/users", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return data;
}

export async function listRolloutHistory(params?: {
  feature_flag_id?: string;
  environment_name?: string;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResponse<RolloutHistoryEntry>> {
  const { data } = await requestJson<
    PaginatedResponse<RolloutHistoryEntry> | RolloutHistoryEntry[]
  >(`/api/v1/rollout-history${buildQuery(params)}`);
  return normalizeList(data);
}

export interface DashboardQueryFilters {
  [key: string]: string | number | boolean | null | undefined;
  range?: "24h" | "7d" | "30d" | "90d" | "custom";
  start_date?: string;
  end_date?: string;
  environment?: string;
  repository_id?: string;
  flag_key?: string;
  experiment_id?: string;
  event_source?: "all" | "simulator_generated" | "application_telemetry";
}

export async function getDashboardOverview(
  params?: DashboardQueryFilters
): Promise<import("@/types/releaseguard").DashboardOverview> {
  const { data } = await requestJson<import("@/types/releaseguard").DashboardOverview>(
    `/api/v1/dashboard/overview${buildQuery(params)}`
  );
  return data;
}

export async function getDashboardMetrics(
  params?: DashboardQueryFilters
): Promise<import("@/types/releaseguard").DashboardMetrics> {
  const { data } = await requestJson<import("@/types/releaseguard").DashboardMetrics>(
    `/api/v1/dashboard/metrics${buildQuery(params)}`
  );
  return data;
}

export async function getDashboardCharts(
  params?: DashboardQueryFilters
): Promise<import("@/types/releaseguard").DashboardCharts> {
  const { data } = await requestJson<import("@/types/releaseguard").DashboardCharts>(
    `/api/v1/dashboard/charts${buildQuery(params)}`
  );
  return data;
}

export async function getDashboardActivity(params?: {
  limit?: number;
  environment?: string;
}): Promise<import("@/types/releaseguard").ActivityFeedItem[]> {
  const { data } = await requestJson<import("@/types/releaseguard").ActivityFeedItem[]>(
    `/api/v1/dashboard/activity${buildQuery(params)}`
  );
  return Array.isArray(data) ? data : [];
}

export async function getDashboardPendingActions(params?: {
  environment?: string;
}): Promise<import("@/types/releaseguard").PendingActionItem[]> {
  const { data } = await requestJson<import("@/types/releaseguard").PendingActionItem[]>(
    `/api/v1/dashboard/pending-actions${buildQuery(params)}`
  );
  return Array.isArray(data) ? data : [];
}

// Phase 3: Metrics & Analytics
export async function getMetricsOverview(params?: DashboardQueryFilters): Promise<Record<string, unknown>> {
  const { data } = await requestJson<Record<string, unknown>>(`/api/v1/metrics/overview${buildQuery(params)}`);
  return data;
}

export async function getReleaseMetrics(params?: DashboardQueryFilters): Promise<Record<string, unknown>> {
  const { data } = await requestJson<Record<string, unknown>>(`/api/v1/metrics/releases${buildQuery(params)}`);
  return data;
}

export async function getPrMetrics(params?: DashboardQueryFilters): Promise<Record<string, unknown>> {
  const { data } = await requestJson<Record<string, unknown>>(`/api/v1/metrics/pull-requests${buildQuery(params)}`);
  return data;
}

export async function getFeatureFlagMetrics(params?: DashboardQueryFilters): Promise<Record<string, unknown>> {
  const { data } = await requestJson<Record<string, unknown>>(`/api/v1/metrics/feature-flags${buildQuery(params)}`);
  return data;
}

export async function getExperimentMetrics(params?: DashboardQueryFilters): Promise<Record<string, unknown>> {
  const { data } = await requestJson<Record<string, unknown>>(`/api/v1/metrics/experiments${buildQuery(params)}`);
  return data;
}

export async function getAgentMetrics(params?: DashboardQueryFilters): Promise<Record<string, unknown>> {
  const { data } = await requestJson<Record<string, unknown>>(`/api/v1/metrics/agents${buildQuery(params)}`);
  return data;
}

export async function getEventMetrics(params?: DashboardQueryFilters): Promise<Record<string, unknown>> {
  const { data } = await requestJson<Record<string, unknown>>(`/api/v1/metrics/events${buildQuery(params)}`);
  return data;
}

export function getMetricsExportUrl(
  section: "releases" | "pull_requests" | "feature_flags" | "experiments" | "agents" | "events",
  params?: DashboardQueryFilters
): string {
  return `${API_BASE_URL}/api/v1/metrics/export${buildQuery({ ...params, section })}`;
}

// Phase 4: Persistent Scheduling
export interface SchedulePayloadInput {
  name: string;
  description?: string | null;
  job_type: import("@/types/releaseguard").ScheduleJobType;
  frequency: import("@/types/releaseguard").ScheduleFrequency;
  cron_expression?: string | null;
  interval_minutes?: number | null;
  timezone: string;
  start_at?: string | null;
  end_at?: string | null;
  configuration?: Record<string, unknown>;
  retry_policy?: import("@/types/releaseguard").ScheduleRetryPolicy;
  notification_preference?: import("@/types/releaseguard").ScheduleNotificationPref;
  enabled?: boolean;
}

export async function getSchedules(params?: {
  job_type?: string;
  enabled?: boolean;
  environment?: string;
  last_status?: string;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResponse<import("@/types/releaseguard").ScheduledJobItem>> {
  const { data } = await requestJson<PaginatedResponse<import("@/types/releaseguard").ScheduledJobItem>>(
    `/api/v1/schedules${buildQuery(params)}`
  );
  return data;
}

export async function previewSchedule(body: {
  frequency?: string;
  cron_expression?: string | null;
  interval_minutes?: number | null;
  timezone: string;
  start_at?: string | null;
  end_at?: string | null;
  nl_prompt?: string | null;
}): Promise<import("@/types/releaseguard").SchedulePreviewResponse> {
  const { data } = await requestJson<import("@/types/releaseguard").SchedulePreviewResponse>(
    "/api/v1/schedules/preview",
    {
      method: "POST",
      body: JSON.stringify(body),
    }
  );
  return data;
}

export async function createSchedule(
  body: SchedulePayloadInput
): Promise<import("@/types/releaseguard").ScheduledJobItem> {
  const { data } = await requestJson<import("@/types/releaseguard").ScheduledJobItem>("/api/v1/schedules", {
    method: "POST",
    body: JSON.stringify(body),
  });
  return data;
}

export async function updateSchedule(
  id: string,
  body: Partial<SchedulePayloadInput>
): Promise<import("@/types/releaseguard").ScheduledJobItem> {
  const { data } = await requestJson<import("@/types/releaseguard").ScheduledJobItem>(`/api/v1/schedules/${id}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
  return data;
}

export async function deleteSchedule(id: string): Promise<{ deleted: boolean; history_preserved: boolean }> {
  const { data } = await requestJson<{ deleted: boolean; history_preserved: boolean }>(
    `/api/v1/schedules/${id}`,
    { method: "DELETE" }
  );
  return data;
}

export async function pauseSchedule(id: string): Promise<import("@/types/releaseguard").ScheduledJobItem> {
  const { data } = await requestJson<import("@/types/releaseguard").ScheduledJobItem>(
    `/api/v1/schedules/${id}/pause`,
    { method: "POST" }
  );
  return data;
}

export async function resumeSchedule(id: string): Promise<import("@/types/releaseguard").ScheduledJobItem> {
  const { data } = await requestJson<import("@/types/releaseguard").ScheduledJobItem>(
    `/api/v1/schedules/${id}/resume`,
    { method: "POST" }
  );
  return data;
}

export async function runScheduleNow(id: string): Promise<import("@/types/releaseguard").JobExecutionItem> {
  const { data } = await requestJson<import("@/types/releaseguard").JobExecutionItem>(
    `/api/v1/schedules/${id}/run`,
    { method: "POST" }
  );
  return data;
}

export async function getScheduleExecutions(
  id: string,
  params?: { limit?: number; offset?: number }
): Promise<PaginatedResponse<import("@/types/releaseguard").JobExecutionItem>> {
  const { data } = await requestJson<PaginatedResponse<import("@/types/releaseguard").JobExecutionItem>>(
    `/api/v1/schedules/${id}/executions${buildQuery(params)}`
  );
  return data;
}

export async function getAllJobExecutions(params?: {
  scheduled_job_id?: string;
  job_type?: string;
  status?: string;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResponse<import("@/types/releaseguard").JobExecutionItem>> {
  const { data } = await requestJson<PaginatedResponse<import("@/types/releaseguard").JobExecutionItem>>(
    `/api/v1/schedules/executions${buildQuery(params)}`
  );
  return data;
}

// Phase 5: Notifications, Workspace SSE & Deep System Health
export async function listNotifications(params?: {
  category?: string;
  severity?: string;
  unread_only?: boolean;
  unresolved_only?: boolean;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResponse<import("@/types/releaseguard").NotificationItem>> {
  const { data } = await requestJson<PaginatedResponse<import("@/types/releaseguard").NotificationItem>>(
    `/api/v1/notifications${buildQuery(params)}`
  );
  return data;
}

export async function getUnreadNotificationCount(): Promise<{
  unread_count: number;
  critical_unread_count: number;
}> {
  const { data } = await requestJson<{ unread_count: number; critical_unread_count: number }>(
    "/api/v1/notifications/unread-count"
  );
  return data;
}

export async function markNotificationRead(
  id: string
): Promise<import("@/types/releaseguard").NotificationItem> {
  const { data } = await requestJson<import("@/types/releaseguard").NotificationItem>(
    `/api/v1/notifications/${id}/read`,
    { method: "PATCH" }
  );
  return data;
}

export async function resolveNotification(
  id: string
): Promise<import("@/types/releaseguard").NotificationItem> {
  const { data } = await requestJson<import("@/types/releaseguard").NotificationItem>(
    `/api/v1/notifications/${id}/resolve`,
    { method: "PATCH" }
  );
  return data;
}

export async function markAllNotificationsRead(): Promise<{ marked_read: number }> {
  const { data } = await requestJson<{ marked_read: number }>("/api/v1/notifications/read-all", {
    method: "POST",
  });
  return data;
}

export async function clearResolvedNotifications(): Promise<{ cleared_count: number }> {
  const { data } = await requestJson<{ cleared_count: number }>(
    "/api/v1/notifications/clear-resolved",
    { method: "POST" }
  );
  return data;
}

export async function getNotificationPreferences(): Promise<
  import("@/types/releaseguard").NotificationPreference
> {
  const { data } = await requestJson<import("@/types/releaseguard").NotificationPreference>(
    "/api/v1/notifications/preferences"
  );
  return data;
}

export async function updateNotificationPreferences(
  patch: Partial<import("@/types/releaseguard").NotificationPreference>
): Promise<import("@/types/releaseguard").NotificationPreference> {
  const { data } = await requestJson<import("@/types/releaseguard").NotificationPreference>(
    "/api/v1/notifications/preferences",
    {
      method: "PATCH",
      body: JSON.stringify(patch),
    }
  );
  return data;
}

export function buildStreamUrl(
  path: string,
  query?: Record<string, string | number | boolean | null | undefined>
): string {
  const tok = getStoredAuthToken();
  return `${API_BASE_URL}${path}${buildQuery({
    ...query,
    token: tok || undefined,
  })}`;
}

export function getWorkspaceStreamUrl(afterSeq = 0): string {
  return buildStreamUrl("/api/v1/events/stream", {
    after_seq: afterSeq > 0 ? afterSeq : undefined,
  });
}

export function getAllExecutionsStreamUrl(): string {
  return buildStreamUrl("/api/v1/agent-executions/stream");
}

export function getExecutionStreamUrl(executionId: string): string {
  return buildStreamUrl(`/api/v1/agent-executions/${executionId}/stream`);
}

export function getAgentTaskStreamUrl(taskId: string, afterSeq = 0): string {
  return buildStreamUrl(`/api/v1/agent/tasks/${taskId}/stream`, {
    after_seq: afterSeq > 0 ? afterSeq : undefined,
  });
}

export async function getDeepSystemHealth(): Promise<
  import("@/types/releaseguard").DeepSystemHealth
> {
  const { data } = await requestJson<import("@/types/releaseguard").DeepSystemHealth>(
    "/api/v1/system/health"
  );
  return data;
}

export async function getSystemWorkersStatus(): Promise<{
  agent_tasks: Array<Record<string, unknown>>;
  job_executions: Array<Record<string, unknown>>;
}> {
  const { data } = await requestJson<{
    agent_tasks: Array<Record<string, unknown>>;
    job_executions: Array<Record<string, unknown>>;
  }>("/api/v1/system/workers");
  return data;
}

export async function getSystemSchedulerStatus(): Promise<{
  worker: Record<string, unknown>;
  counts: Record<string, number>;
  upcoming: Array<Record<string, unknown>>;
}> {
  const { data } = await requestJson<{
    worker: Record<string, unknown>;
    counts: Record<string, number>;
    upcoming: Array<Record<string, unknown>>;
  }>("/api/v1/system/scheduler");
  return data;
}

// Progressive Delivery Engine (Phase 4)
export async function listRollouts(params?: {
  status?: ProgressiveRolloutStatus;
  environment?: string;
  release_id?: string;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResponse<ProgressiveRolloutRecord>> {
  const { data } = await requestJson<PaginatedResponse<ProgressiveRolloutRecord>>(
    `/api/v1/rollouts${buildQuery(params)}`,
  );
  return data;
}

export async function createRollout(
  body: ProgressiveRolloutCreateInput,
): Promise<ProgressiveRolloutDetail> {
  const { data } = await requestJson<ProgressiveRolloutDetail>("/api/v1/rollouts", {
    method: "POST",
    body: JSON.stringify(body),
  });
  return data;
}

export async function getRolloutDetail(rolloutId: string): Promise<ProgressiveRolloutDetail> {
  const { data } = await requestJson<ProgressiveRolloutDetail>(`/api/v1/rollouts/${rolloutId}`);
  return data;
}

export async function validateRollout(
  rolloutId: string,
): Promise<{ valid: boolean; blockers: string[] }> {
  const { data } = await requestJson<{ valid: boolean; blockers: string[] }>(
    `/api/v1/rollouts/${rolloutId}/validate`,
    { method: "POST" },
  );
  return data;
}

export async function startRollout(
  rolloutId: string,
  body?: { reason?: string; has_production_approval?: boolean },
): Promise<ProgressiveRolloutDetail> {
  const { data } = await requestJson<ProgressiveRolloutDetail>(
    `/api/v1/rollouts/${rolloutId}/start`,
    { method: "POST", body: JSON.stringify(body ?? {}) },
  );
  return data;
}

export async function evaluateRolloutStage(
  rolloutId: string,
  stageId: string,
): Promise<RolloutDecision> {
  const { data } = await requestJson<RolloutDecision>(
    `/api/v1/rollouts/${rolloutId}/stages/${stageId}/evaluate`,
    { method: "POST" },
  );
  return data;
}

export async function advanceRolloutStage(
  rolloutId: string,
  stageId: string,
  body?: { reason?: string; has_production_approval?: boolean },
): Promise<ProgressiveRolloutDetail> {
  const { data } = await requestJson<ProgressiveRolloutDetail>(
    `/api/v1/rollouts/${rolloutId}/stages/${stageId}/advance`,
    { method: "POST", body: JSON.stringify(body ?? {}) },
  );
  return data;
}

export async function pauseRollout(
  rolloutId: string,
  body?: { reason?: string },
): Promise<ProgressiveRolloutDetail> {
  const { data } = await requestJson<ProgressiveRolloutDetail>(
    `/api/v1/rollouts/${rolloutId}/pause`,
    { method: "POST", body: JSON.stringify(body ?? {}) },
  );
  return data;
}

export async function resumeRollout(rolloutId: string): Promise<ProgressiveRolloutDetail> {
  const { data } = await requestJson<ProgressiveRolloutDetail>(
    `/api/v1/rollouts/${rolloutId}/resume`,
    { method: "POST" },
  );
  return data;
}

export async function cancelRollout(
  rolloutId: string,
  body?: { reason?: string },
): Promise<ProgressiveRolloutDetail> {
  const { data } = await requestJson<ProgressiveRolloutDetail>(
    `/api/v1/rollouts/${rolloutId}/cancel`,
    { method: "POST", body: JSON.stringify(body ?? {}) },
  );
  return data;
}

export async function executeRolloutRollback(
  rolloutId: string,
  body?: { reason?: string; has_production_approval?: boolean },
): Promise<RollbackOperation> {
  const { data } = await requestJson<RollbackOperation>(
    `/api/v1/rollouts/${rolloutId}/rollback/execute`,
    { method: "POST", body: JSON.stringify(body ?? {}) },
  );
  return data;
}

export function getRolloutStreamUrl(rolloutId: string, afterSeq = 0): string {
  return buildStreamUrl(`/api/v1/rollouts/${rolloutId}/stream`, {
    after_seq: afterSeq > 0 ? afterSeq : undefined,
  });
}

// Release Intelligence & Learning Engine (Phase 5)
export async function getIntelligenceOverview(params?: {
  days?: number;
  environment?: string;
  repository_id?: string;
}): Promise<IntelligenceOverview> {
  const { data } = await requestJson<IntelligenceOverview>(
    `/api/v1/intelligence/overview${buildQuery(params)}`,
  );
  return data;
}

export async function triggerIntelligenceAnalysis(body?: {
  analysis_type?: string;
  repository_id?: string;
}): Promise<IntelligenceAnalysisRun> {
  const { data } = await requestJson<IntelligenceAnalysisRun>("/api/v1/intelligence/analyze", {
    method: "POST",
    body: JSON.stringify(body ?? {}),
  });
  return data;
}

export async function listFailurePatterns(params?: {
  repository_id?: string;
  category?: string;
  limit?: number;
}): Promise<PaginatedResponse<ReleaseFailurePattern>> {
  const { data } = await requestJson<PaginatedResponse<ReleaseFailurePattern>>(
    `/api/v1/intelligence/failure-patterns${buildQuery(params)}`,
  );
  return data;
}

export async function listRepositoryIntelligence(): Promise<
  PaginatedResponse<RepositoryIntelligenceProfile>
> {
  const { data } = await requestJson<PaginatedResponse<RepositoryIntelligenceProfile>>(
    "/api/v1/intelligence/repositories",
  );
  return data;
}

export async function getRepositoryIntelligence(
  repositoryId: string,
): Promise<RepositoryIntelligenceProfile> {
  const { data } = await requestJson<RepositoryIntelligenceProfile>(
    `/api/v1/intelligence/repositories/${repositoryId}`,
  );
  return data;
}

export async function listDependencyIntelligence(): Promise<{
  items: DependencyIntelligenceItem[];
  total: number;
}> {
  const { data } = await requestJson<{ items: DependencyIntelligenceItem[]; total: number }>(
    "/api/v1/intelligence/dependencies",
  );
  return data;
}

export async function getRollbackAnalysis(category?: string): Promise<{
  total_rollbacks: number;
  top_causes: Array<{ category: string; count: number }>;
  by_environment: Record<string, number>;
  by_rollout_percentage: Record<string, number>;
  avg_recovery_seconds?: number | null;
  rollbacks: Array<Record<string, unknown>>;
}> {
  const { data } = await requestJson<{
    total_rollbacks: number;
    top_causes: Array<{ category: string; count: number }>;
    by_environment: Record<string, number>;
    by_rollout_percentage: Record<string, number>;
    avg_recovery_seconds?: number | null;
    rollbacks: Array<Record<string, unknown>>;
  }>(`/api/v1/intelligence/rollback-analysis${buildQuery({ category })}`);
  return data;
}

export async function getRecommendationAccuracy(
  repository_id?: string,
): Promise<RecommendationAccuracyMetrics> {
  const { data } = await requestJson<RecommendationAccuracyMetrics>(
    `/api/v1/intelligence/recommendations/accuracy${buildQuery({ repository_id })}`,
  );
  return data;
}

export async function listRecommendationOutcomes(): Promise<
  PaginatedResponse<RecommendationOutcomeRecord>
> {
  const { data } = await requestJson<PaginatedResponse<RecommendationOutcomeRecord>>(
    "/api/v1/intelligence/recommendations",
  );
  return data;
}

export async function listPolicyRecommendations(params?: {
  review_status?: PolicyReviewStatus;
}): Promise<PaginatedResponse<PolicyRecommendationRecord>> {
  const { data } = await requestJson<PaginatedResponse<PolicyRecommendationRecord>>(
    `/api/v1/intelligence/policy-recommendations${buildQuery(params)}`,
  );
  return data;
}

export async function reviewPolicyRecommendation(
  recommendationId: string,
  body: { decision: string; notes?: string; modified_configuration?: Record<string, unknown> },
): Promise<PolicyRecommendationRecord> {
  const { data } = await requestJson<PolicyRecommendationRecord>(
    `/api/v1/intelligence/policy-recommendations/${recommendationId}/review`,
    { method: "POST", body: JSON.stringify(body) },
  );
  return data;
}

export async function approvePolicyRecommendation(
  recommendationId: string,
  body?: { notes?: string },
): Promise<PolicyRecommendationRecord> {
  const { data } = await requestJson<PolicyRecommendationRecord>(
    `/api/v1/intelligence/policy-recommendations/${recommendationId}/approve`,
    { method: "POST", body: JSON.stringify(body ?? {}) },
  );
  return data;
}

export async function implementPolicyRecommendation(
  recommendationId: string,
): Promise<PolicyRecommendationRecord> {
  const { data } = await requestJson<PolicyRecommendationRecord>(
    `/api/v1/intelligence/policy-recommendations/${recommendationId}/implement`,
    { method: "POST" },
  );
  return data;
}

export async function verifyPolicyRecommendation(
  recommendationId: string,
): Promise<PolicyRecommendationRecord> {
  const { data } = await requestJson<PolicyRecommendationRecord>(
    `/api/v1/intelligence/policy-recommendations/${recommendationId}/verify`,
    { method: "POST" },
  );
  return data;
}

export async function queryReleaseKnowledgeBase(body: {
  question: string;
  repository_id?: string;
}): Promise<IntelligenceKnowledgeResponse> {
  const { data } = await requestJson<IntelligenceKnowledgeResponse>("/api/v1/intelligence/query", {
    method: "POST",
    body: JSON.stringify(body),
  });
  return data;
}

// Phase 6: Developer Experience Integration
export async function listGitHubInstallations(): Promise<GitHubInstallationRecord[]> {
  const { data } = await requestJson<GitHubInstallationRecord[]>(
    "/api/v1/integrations/github/installations",
  );
  return data;
}

export async function listGitHubWebhookEvents(): Promise<GitHubWebhookEventRecord[]> {
  const { data } = await requestJson<GitHubWebhookEventRecord[]>(
    "/api/v1/integrations/github/events",
  );
  return data;
}

export async function retryGitHubWebhookEvent(
  eventId: string,
): Promise<GitHubWebhookEventRecord> {
  const { data } = await requestJson<GitHubWebhookEventRecord>(
    `/api/v1/integrations/github/events/${eventId}/retry`,
    { method: "POST" },
  );
  return data;
}

export async function listNotificationIntegrations(): Promise<NotificationIntegrationSummary> {
  const { data } = await requestJson<NotificationIntegrationSummary>(
    "/api/v1/integrations/notifications",
  );
  return data;
}

export async function connectSlackWebhook(body: {
  webhook_url: string;
  channel_label: string;
}): Promise<{ id: string; provider: string; status: string }> {
  const { data } = await requestJson<{ id: string; provider: string; status: string }>(
    "/api/v1/integrations/slack/connect",
    { method: "POST", body: JSON.stringify(body) },
  );
  return data;
}

export async function connectDiscordWebhook(body: {
  webhook_url: string;
  channel_label: string;
}): Promise<{ id: string; provider: string; status: string }> {
  const { data } = await requestJson<{ id: string; provider: string; status: string }>(
    "/api/v1/integrations/discord/connect",
    { method: "POST", body: JSON.stringify(body) },
  );
  return data;
}

export async function generateReleaseReadinessReport(
  releaseId: string,
): Promise<ReleaseReadinessReportRecord> {
  const { data } = await requestJson<ReleaseReadinessReportRecord>(
    `/api/v1/releases/${releaseId}/reports`,
    { method: "POST" },
  );
  return data;
}

export async function createReportShareLink(
  reportId: string,
  expiresInHours = 24,
): Promise<ShareableReportRecord> {
  const { data } = await requestJson<ShareableReportRecord>(`/api/v1/reports/${reportId}/share`, {
    method: "POST",
    body: JSON.stringify({ expires_in_hours: expiresInHours }),
  });
  return data;
}

export async function accessSharedReport(token: string): Promise<ReleaseReadinessReportRecord> {
  const { data } = await requestJson<ReleaseReadinessReportRecord>(`/api/v1/shared/${token}`);
  return data;
}

// Phase 7: Multi-Repository Release Intelligence
export async function listOrganizations(): Promise<OrganizationRecord[]> {
  const { data } = await requestJson<OrganizationRecord[]>("/api/v1/organizations");
  return data;
}

export async function createOrganization(body: {
  name: string;
  slug: string;
}): Promise<OrganizationRecord> {
  const { data } = await requestJson<OrganizationRecord>("/api/v1/organizations", {
    method: "POST",
    body: JSON.stringify(body),
  });
  return data;
}

export async function getOrganizationReleaseOverview(
  orgId: string,
): Promise<OrganizationReleaseOverview> {
  const { data } = await requestJson<OrganizationReleaseOverview>(
    `/api/v1/organizations/${orgId}/release-overview`,
  );
  return data;
}

export async function getOrganizationDependencyGraph(
  orgId: string,
): Promise<DependencyGraphData> {
  const { data } = await requestJson<DependencyGraphData>(
    `/api/v1/organizations/${orgId}/dependency-graph`,
  );
  return data;
}

export async function listCoordinatedReleasePlans(
  orgId: string,
): Promise<CoordinatedReleasePlanRecord[]> {
  const { data } = await requestJson<CoordinatedReleasePlanRecord[]>(
    `/api/v1/organizations/${orgId}/coordinated-releases`,
  );
  return data;
}

export async function approveCoordinatedReleasePlan(
  planId: string,
): Promise<CoordinatedReleasePlanRecord> {
  const { data } = await requestJson<CoordinatedReleasePlanRecord>(
    `/api/v1/coordinated-releases/${planId}/approve`,
    { method: "POST" },
  );
  return data;
}

export async function startCoordinatedReleasePlan(
  planId: string,
): Promise<CoordinatedReleasePlanRecord> {
  const { data } = await requestJson<CoordinatedReleasePlanRecord>(
    `/api/v1/coordinated-releases/${planId}/start`,
    { method: "POST" },
  );
  return data;
}

export async function getOrganizationRepositoryRankings(
  orgId: string,
): Promise<RepositoryHealthSnapshotRecord[]> {
  const { data } = await requestJson<RepositoryHealthSnapshotRecord[]>(
    `/api/v1/organizations/${orgId}/repository-rankings`,
  );
  return data;
}

export async function listOrganizationPolicies(
  orgId: string,
): Promise<OrganizationReleasePolicyRecord[]> {
  const { data } = await requestJson<OrganizationReleasePolicyRecord[]>(
    `/api/v1/organizations/${orgId}/policies`,
  );
  return data;
}

export async function publishOrganizationPolicy(
  orgId: string,
  policyId: string,
): Promise<OrganizationReleasePolicyRecord> {
  const { data } = await requestJson<OrganizationReleasePolicyRecord>(
    `/api/v1/organizations/${orgId}/policies/${policyId}/publish`,
    { method: "POST" },
  );
  return data;
}

export async function queryOrganizationIntelligence(
  orgId: string,
  question: string,
): Promise<{
  organization_id: string;
  question: string;
  direct_answer: string;
  supporting_evidence: Record<string, unknown>;
}> {
  const { data } = await requestJson<{
    organization_id: string;
    question: string;
    direct_answer: string;
    supporting_evidence: Record<string, unknown>;
  }>(`/api/v1/organizations/${orgId}/intelligence/query`, {
    method: "POST",
    body: JSON.stringify({ question }),
  });
  return data;
}

// Phase 8: Developer Productivity & Benchmarks
export type BenchmarkWorkflowType =
  | "pr_review"
  | "flag_setup"
  | "experiment_setup"
  | "release_decision"
  | "complete_release";

export type BenchmarkEvidenceClassification =
  | "VERIFIED_MEASURED"
  | "ESTIMATED"
  | "SIMULATED"
  | "INCOMPLETE";

export interface BenchmarkStageRecord {
  id: string;
  stage_order: number;
  stage_key: string;
  stage_name: string;
  started_at: string | null;
  completed_at: string | null;
  duration_seconds: number;
  active_developer_seconds: number;
  unattended_execution_seconds: number;
  api_call_count: number;
  agent_call_count: number;
  human_intervention_seconds: number;
  retry_count: number;
  failure_count: number;
  success: boolean;
  evidence_classification: BenchmarkEvidenceClassification;
  manual_baseline_seconds: number | null;
  details: Record<string, unknown>;
}

export interface BenchmarkImpactMetrics {
  automated_duration_seconds: number;
  manual_baseline_seconds: number | null;
  time_saved_seconds: number | null;
  pct_saved: number | null;
  active_developer_seconds: number;
  unattended_execution_seconds: number;
  active_developer_time_saved_seconds: number | null;
  automation_coverage_pct: number;
  baseline_omitted_reason?: string;
}

export interface BenchmarkRunRecord {
  id: string;
  benchmark_id: string;
  workflow_type: BenchmarkWorkflowType;
  execution_id: string | null;
  started_at: string | null;
  completed_at: string | null;
  total_duration_seconds: number;
  active_developer_seconds: number;
  unattended_execution_seconds: number;
  api_call_count: number;
  agent_call_count: number;
  human_intervention_seconds: number;
  human_intervention_count: number;
  approval_latency_seconds: number | null;
  retry_count: number;
  failure_count: number;
  success: boolean;
  environment: string;
  scenario: string;
  evidence_classification: BenchmarkEvidenceClassification;
  manual_baseline_seconds: number | null;
  manual_baseline_source: string | null;
  impact_metrics: BenchmarkImpactMetrics;
  metadata_json: Record<string, unknown>;
  created_at: string | null;
  stages: BenchmarkStageRecord[];
}

export interface BenchmarkDurationStats {
  mean: number | null;
  median: number | null;
  p95: number | null;
  min: number | null;
  max: number | null;
}

export interface BenchmarkBaselineComparison {
  runs_with_baseline: number;
  mean_manual_baseline_seconds: number;
  mean_automated_seconds: number;
  mean_time_saved_seconds: number;
  pct_saved: number | null;
}

export interface BenchmarkGroupMetrics {
  total_runs: number;
  successful_runs: number;
  failed_runs: number;
  completion_rate: number;
  failure_rate: number;
  retry_rate: number;
  total_retries: number;
  total_failures: number;
  human_intervention_frequency: number;
  mean_human_intervention_seconds: number;
  mean_approval_latency_seconds: number | null;
  automation_coverage_pct: number;
  mean_active_developer_seconds: number;
  mean_unattended_execution_seconds: number;
  duration_stats: BenchmarkDurationStats;
  baseline_comparison: BenchmarkBaselineComparison | null;
}

export interface BenchmarkStageComparisonItem {
  stage_key: string;
  stage_name: string;
  sample_count: number;
  mean_duration_seconds: number;
  median_duration_seconds: number | null;
  p95_duration_seconds: number | null;
  manual_baseline_seconds: number | null;
  time_saved_seconds: number | null;
  api_calls: number;
  agent_calls: number;
  retries: number;
  failures: number;
}

export interface ManualBaselineStageSpec {
  stage_key: string;
  stage_name: string;
  manual_baseline_seconds: number;
  rationale: string;
}

export interface ManualBaselineSpec {
  workflow_type: BenchmarkWorkflowType;
  label: string;
  manual_baseline_seconds: number;
  manual_range_seconds: [number, number] | null;
  manual_baseline_source: string;
  rationale: string;
  evidence_classification: BenchmarkEvidenceClassification;
  stages: ManualBaselineStageSpec[];
}

export interface BenchmarkSummaryResponse {
  overall: BenchmarkGroupMetrics;
  evidence_classifications_present: BenchmarkEvidenceClassification[];
  mixed_evidence_warning: string | null;
  by_evidence_classification: Record<string, BenchmarkGroupMetrics>;
  by_workflow_type: Record<string, BenchmarkGroupMetrics>;
  stage_comparison: BenchmarkStageComparisonItem[];
  manual_baselines: ManualBaselineSpec[];
  filters?: {
    workflow_type: string | null;
    environment: string | null;
    evidence_classification: string | null;
    limit: number;
  };
}

export interface BenchmarkRunsResponse {
  runs: BenchmarkRunRecord[];
  count: number;
  limit: number;
  offset: number;
}

export interface TriggerBenchmarkRequest {
  workflow_type: BenchmarkWorkflowType;
  environment: "development" | "staging";
  scenario?: string;
  require_live?: boolean;
  human_intervention_seconds?: number;
  include_baseline?: boolean;
}

export async function getBenchmarkSummary(params?: {
  workflow_type?: BenchmarkWorkflowType;
  environment?: string;
  evidence_classification?: BenchmarkEvidenceClassification;
  limit?: number;
}): Promise<BenchmarkSummaryResponse> {
  const qs = buildQuery(params);
  const { data } = await requestJson<BenchmarkSummaryResponse>(`/api/v1/benchmarks/summary${qs}`);
  return data;
}

export async function getBenchmarkBaselines(): Promise<{ baselines: ManualBaselineSpec[] }> {
  const { data } = await requestJson<{ baselines: ManualBaselineSpec[] }>(
    "/api/v1/benchmarks/baselines"
  );
  return data;
}

export async function listBenchmarkRuns(params?: {
  workflow_type?: BenchmarkWorkflowType;
  environment?: string;
  evidence_classification?: BenchmarkEvidenceClassification;
  success?: boolean;
  limit?: number;
  offset?: number;
}): Promise<BenchmarkRunsResponse> {
  const qs = buildQuery(params);
  const { data } = await requestJson<BenchmarkRunsResponse>(`/api/v1/benchmarks/runs${qs}`);
  return data;
}

export async function getBenchmarkRunDetail(
  benchmarkId: string
): Promise<{ run: BenchmarkRunRecord }> {
  const { data } = await requestJson<{ run: BenchmarkRunRecord }>(
    `/api/v1/benchmarks/runs/${encodeURIComponent(benchmarkId)}`
  );
  return data;
}

export async function triggerBenchmarkRun(
  body: TriggerBenchmarkRequest
): Promise<{ run: BenchmarkRunRecord }> {
  const env = (body.environment || "").trim().toLowerCase();
  if (env === "production" || env === "prod") {
    throw new ApiError({
      status: 400,
      code: "PRODUCTION_BENCHMARK_BLOCKED",
      message: "Benchmarks are strictly blocked in production. Use development or staging.",
    });
  }
  const { data } = await requestJson<{ run: BenchmarkRunRecord }>("/api/v1/benchmarks/run", {
    method: "POST",
    body: JSON.stringify(body),
  });
  return data;
}

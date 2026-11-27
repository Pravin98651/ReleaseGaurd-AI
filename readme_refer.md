# ReleaseGuard AI — Complete Technical Reference (`readme_refer.md`)

**Last Updated:** `2026-11-27`  
**Repository:** `https://github.com/Pravin98651/ReleaseGaurd-AI` (`main` @ `5bbc859`)  
**Document Purpose:** Single, source-of-truth engineering reference documenting ReleaseGuard AI's actual implementation, architecture, APIs, database schema, hardcoded values, test results, known limitations, and roadmap.  
**Note:** No application code was modified during the creation of this document.

---

## Table of Contents

1. [Repository Structure Overview](#1-repository-structure-overview)
2. [Project Overview and Original Vision](#2-project-overview-and-original-vision)
3. [Complete System Architecture](#3-complete-system-architecture)
4. [Detailed Explanation of Every Implemented Agent](#4-detailed-explanation-of-every-implemented-agent)
5. [End-to-End Workflows](#5-end-to-end-workflows)
6. [Complete API Reference](#6-complete-api-reference)
7. [Frontend Documentation](#7-frontend-documentation)
8. [Technology Stack and Dependencies](#8-technology-stack-and-dependencies)
9. [Hardcoded Values, Configuration, and Mock Data](#9-hardcoded-values-configuration-and-mock-data)
10. [Database and Data Management](#10-database-and-data-management)
11. [Security, Approvals, and Safety Mechanisms](#11-security-approvals-and-safety-mechanisms)
12. [Testing, Verification, and Actual Results](#12-testing-verification-and-actual-results)
13. [Performance and Benchmark Results](#13-performance-and-benchmark-results)
14. [Demo Application and Demonstration Readiness](#14-demo-application-and-demonstration-readiness)
15. [Current Limitations and Incomplete Functionality](#15-current-limitations-and-incomplete-functionality)
16. [Future Improvements and Prioritized Roadmap](#16-future-improvements-and-prioritized-roadmap)
17. [Setup, Installation, and Execution Guide](#17-setup-installation-and-execution-guide)
18. [Final Project Status and Honest Assessment](#18-final-project-status-and-honest-assessment)

---

## 1. Repository Structure Overview

```text
ReleaseGuard AI/
├── .env.example                 # 44+ environment variables template
├── docker-compose.yml           # 5 services: postgres, backend, frontend, demo-backend, demo-frontend
├── README.md                    # Judge-facing 12-section overview
├── readme_refer.md              # This complete technical reference
├── backend/
│   ├── Dockerfile               # Python 3.14-slim non-root container (appuser uid=1001)
│   ├── requirements.txt         # FastAPI, SQLAlchemy, Alembic, LangGraph, google-genai, Flagsmith
│   ├── alembic.ini              # Alembic configuration
│   ├── alembic/versions/        # 0001_initial_schema.py .. 0015_gemini_35_default.py
│   ├── scripts/
│   │   ├── phase1_live_proof.py     # 3-run live Phase 1 E2E proof driver
│   │   ├── phase2_cleanup_proof.py  # Live Phase 2 cleanup lifecycle proof driver
│   │   └── run_benchmark.py         # Repeatable live Flagsmith productivity benchmark CLI
│   ├── tests/                   # 172 pytest unit/integration/security/agent tests
│   └── app/
│       ├── main.py              # FastAPI app factory, CORS, lifespan, scheduler startup
│       ├── core/                # config.py (Settings), database.py, security.py (Fernet/JWT/hash)
│       ├── models/              # SQLAlchemy 2.0 ORM models (72 app tables)
│       ├── schemas/             # Pydantic v2 request/response & 36 tool I/O schemas
│       ├── integrations/        # flagsmith_client.py, github_client.py
│       ├── analytics/           # bayesian.py, recommendations.py, flag_health.py, incidents.py
│       ├── services/            # PolicyEngine, ReleaseOrchestrator, BenchmarkService, Risk, Rollouts, etc.
│       ├── agents/              # supervisor.py (LangGraph), gemini_client.py, approval_executor.py
│       │   ├── specialists/     # pr_agent.py, flag_agent.py, experiment_agent.py
│       │   └── tools/           # pr_tools.py (11), flag_tools.py (15), experiment_tools.py (10)
│       └── api/v1/              # 29 FastAPI routers mounted under /api/v1
├── frontend/
│   ├── Dockerfile               # Node 24-alpine multi-stage non-root build (nextjs uid=1001)
│   ├── package.json             # Next.js 16.4.6, React 19.3.0, Tailwind 4.3.3, Recharts 3.11.1
│   ├── app/                     # 22 top-level routes + dynamic sub-routes (32 build routes)
│   ├── components/              # AppShell, AuthGate, DemoPathBar, EvidenceBadge, charts, modals
│   ├── hooks/                   # use-control-plane-status.ts
│   ├── lib/                     # api.ts, sse.ts, utils.ts
│   └── __tests__/               # 11 Vitest files (33 tests)
├── demo-app/                    # NovaShop E-Commerce Demo Storefront
│   ├── backend/                 # FastAPI (:8001) + Flagsmith Python SDK + checkout/simulator/auth
│   ├── frontend/                # Next.js 16 (:3001) + @flagsmith/flagsmith JS SDK + ShopperLoginModal
│   └── tests/                   # 16 pytest tests
└── docs/                        # Audit reports, phase proofs, screenshots (01-07), hackathon guides
```

---

## 2. Project Overview and Original Vision

### What Problem It Solves
Modern release engineering breaks at the seams between **pull request code review**, **feature flagging**, **A/B experimentation**, **production approval**, **progressive delivery**, and **stale-flag cleanup**. Traditional feature-flag dashboards (including standalone Flagsmith) manage flag states, but do not inspect PR diffs for unflagged risk, validate AST/TSX patches, compute deterministic Bayesian expected loss with guardrail gates, or open cleanup PRs after a rollout reaches 100%.

### Core Idea & Value Proposition
**ReleaseGuard AI** is an **Autonomous AI Release Engineer** built for the **WeMakeDevs Flagsmith Hackathon — Track 02 (AI Agents and Feature Flags)**. Its core architectural principle is strict separation of concerns:
1. **AI Reasons (`Gemini`, `AFC = Disabled`)**: Proposes tool calls, risk findings, flag opportunities, and plain-English narratives.
2. **Python Computes (`analytics/` & `services/`)**: Executes deterministic Beta-Binomial posteriors (`50,000` Monte Carlo draws), 7-dimension risk scores, and Flag Health scores with zero LLM involvement.
3. **PolicyEngine Gates (`policy_engine.py`)**: Classifies every action as `FORBIDDEN`, `Category A` (auto), `Category B` (non-prod / Draft PR), or `Category C` (mandatory non-self human approval).
4. **Live Readback Verifies (`approval_executor.py`)**: Checks `expected_precondition` for external drift (`409` on mismatch), executes the mutation, and calls `verify_live_state()` against Flagsmith/GitHub.

### Target Users
- **Release Engineers & Tech Leads**: Review 7-dim PR risks, approve Category C production promotions/retirements, and monitor canary rollouts.
- **Product & Feature Developers**: Submit natural-language feature requests, review AI-generated Draft PRs, and debug per-user flag evaluations via the Identity Explainer.

---

## 3. Complete System Architecture

### 3.1 High-Level System Architecture

```mermaid
flowchart LR
    OP["Release Engineer (:3000)"] --> FE["Next.js 16 Control Plane (Neumorphism UI)"]
    FE <-->|"REST + SSE + JWT"| BE["FastAPI Backend (:8000, 29 routers)"]
    BE <--> SUP["ReleaseGuardSupervisor (LangGraph StateGraph)"]
    BE <--> ENG["Deterministic Engines (Policy, Bayesian, Risk, Rollout, Health)"]
    BE <--> DB["PostgreSQL 16 (:5432, Alembic 0001-0015)"]

    SH["NovaShop Shopper (:3001)"] --> DF["NovaShop Next.js 16 UI"]
    DF --> DBK["NovaShop FastAPI (:8001)"]
    DF <-->|"Flagsmith JS SDK"| FS["Flagsmith Cloud #56055"]
    DBK <-->|"Flagsmith Python SDK"| FS
    DBK -->|"POST /api/v1/events/ingest"| BE

    ENG <-->|"Mgmt v1/v2 + Edge API"| FS
    ENG <-->|"Draft PRs, Diffs, Checks"| GH["GitHub REST & Git Data API"]
    SUP <-->|"Manual Tool Calling (AFC Off)"| GM["Google Gemini (gemini-3.5-flash-lite)"]
```

### 3.2 LangGraph Supervisor & Agent Orchestration

```mermaid
flowchart TD
    IN["NL Prompt / Command Center"] --> RT["route_specialist(): pr_agent | flag_agent | experiment_agent"]
    RT --> LLM["specialist_llm (Gemini google-genai, AFC=Disabled)"]
    LLM -->|"Proposed tool_calls"| VAL["Pydantic v2 Schema + Context Scope Check"]
    VAL -->|"Invalid"| ERR["Return validation error to LLM"]
    VAL -->|"Valid"| POL["PolicyEngine.evaluate_action()"]
    POL -->|"FORBIDDEN"| BLK["403 Hard Block + AuditLog"]
    POL -->|"Category A"| RUN["execute_tool_call() + AuditLog"]
    POL -->|"Category B/C (approval needed)"| INT["Create Approval (SHA-256 + precondition) & LangGraph interrupt()"]
    INT -->|"Approved (non-self)"| DRIFT["Drift Check -> execute_approval_request() -> verify_live_state()"]
    RUN --> LLM
    LLM -->|"Final text response"| OUT["Persist AgentTask + SSE stream"]
```

### 3.3 Complete Request-Processing Lifecycle

```mermaid
sequenceDiagram
    participant U as Operator UI
    participant API as FastAPI /api/v1
    participant POL as PolicyEngine
    participant DB as PostgreSQL
    participant EXT as Flagsmith / GitHub

    U->>API: POST mutation (e.g. toggle prod / promote winner)
    API->>POL: evaluate_action()
    POL-->>API: Category C (requires_approval=True)
    API->>EXT: capture_expected_precondition()
    API->>DB: Insert Approval (PENDING, SHA-256 hash, TTL 900s)
    API-->>U: 202 Accepted (approval_required)
    Note over U,API: Independent Reviewer approves (requested_by_id != decided_by_id)
    U->>API: POST /api/v1/approvals/{id}/approve
    API->>DB: Atomic lock PENDING -> EXECUTING
    API->>EXT: Revalidate live state vs expected_precondition
    API->>EXT: Execute mutation + verify_live_state()
    API->>DB: Mark EXECUTED + AuditLog
    API-->>U: 200 OK (verified)
```

### 3.4 GitHub & Flagsmith Integration Flow

```mermaid
flowchart LR
    GH_PR["GitHub PR Diff"] -->|"github_client.py"| PRA["pr_agent (11 tools)"]
    PRA -->|"PatchValidator (sha_ok, binary_ok, AST)"| DPR["GitHub Draft PR (draft=True)"]
    FS_MGMT["Flagsmith Mgmt v1/v2"] <-->|"flagsmith_client.py (Fernet token)"| FLA["flag_agent (15 tools)"]
    FS_EDGE["Flagsmith Edge API"] <-->|"evaluate_identity_detailed"| FLA
    FS_EDGE <-->|"SDKs"| NOVA["NovaShop (:3001 / :8001)"]
```

### 3.5 Approval and Production-Release Workflow

```mermaid
flowchart TD
    REQ["Operator Requests Prod Mutation"] --> CATC["Category C Approval Created (202)"]
    CATC --> SELF{"Same User? (requested_by == decided_by)"}
    SELF -->|"Yes (all roles incl. ADMIN)"| DENY["403 SELF_APPROVAL_FORBIDDEN"]
    SELF -->|"No (Independent Reviewer)"| LOCK["Atomic PENDING -> EXECUTING"]
    LOCK --> DRIFT{"Live State == Precondition?"}
    DRIFT -->|"No"| DRIFTERR["409 APPROVAL_REVALIDATION_FAILED"]
    DRIFT -->|"Yes"| MUT["Mutate Flagsmith + verify_live_state()"]
    MUT --> REPLAY{"Replay Attempt?"}
    REPLAY -->|"Yes"| REPERR["409 Conflict (Single-Use)"]
```

### 3.6 Experiment Analytics Workflow

```mermaid
flowchart LR
    NOVA["NovaShop / Simulator"] -->|"X-Ingest-Key"| ING["POST /api/v1/events/ingest"]
    ING -->|"event_id dedup"| DB["PostgreSQL experiment_events"]
    DB --> AGG["aggregate_experiment_events() (earliest arm, unique users)"]
    AGG --> BAYES["run_bayesian_analysis() (Beta(1,1), 50k MC draws)"]
    BAYES -->|"n < 100/arm"| INSUF["INSUFFICIENT_DATA (409 on promote)"]
    BAYES -->|"error >= 0.05 or delta breach"| BREACH["GUARDRAIL_BREACHED (409 on promote)"]
    BAYES -->|"n >= 100, clean, loss < 0.005"| WIN["VARIANT_WINS (202 Cat C Approval)"]
```

### 3.7 Database and Persistence Relationships (Core Tables)

```mermaid
erDiagram
    users ||--o{ approvals : "requests / decides"
    repositories ||--o{ pull_requests : contains
    repositories ||--o{ feature_flags : owns
    pull_requests ||--o{ code_changes : generates
    pull_requests ||--o{ release_risk_assessments : assessed_by
    feature_flags ||--o{ experiments : tested_by
    experiments ||--o{ experiment_events : records
    feature_flags ||--o{ progressive_rollouts : rolled_out_via
    releases ||--o{ release_stages : has
    releases ||--o{ approvals : gated_by
    agent_sessions ||--o{ agent_tasks : contains
```

---

## 4. Detailed Explanation of Every Implemented Agent

ReleaseGuard AI uses `ReleaseGuardSupervisor` (`backend/app/agents/supervisor.py`) with **3 specialist modules** (`pr_agent`, `flag_agent`, `experiment_agent`) and **36 Pydantic-validated manual tools** (`backend/app/agents/tools/__init__.py`). Identity Explanation and Cleanup are integrated into `flag_agent` and `pr_agent` rather than separate disconnected nodes.

### A. PR Agent (`pr_agent.py`, `pr_tools.py` — 11 tools)
- **Implemented:** GitHub repo/branch/PR/diff/file retrieval (`github_client.py`), XML untrusted-input diff sandboxing (`wrap_untrusted`), Gemini + static AST risk analysis, 7-dimension risk scoring (`risk_engine`), Flagsmith flag opportunity detection & schema normalization (`_normalize_flag_type`), flag-wrapping & cleanup patch generation, `PatchValidator` (`sha_ok`, `binary_ok`, syntax/AST checks against `head_sha`), Draft PR creation (`draft=True` only), and DX PR comment/Check Run publishing.
- **Human Intervention:** Never merges PRs (`github.merge_pr` is `FORBIDDEN` `403`); Draft PR creation is `Category B` (confirmation configurable).

### B. Feature Flag Agent (`flag_agent.py`, `flag_tools.py` — 15 tools)
- **Implemented:** Flagsmith project/env/flag listing, v1 & v2 Feature Versioning mutations (`_mutate_v1` / `_mutate_v2`), `STANDARD` & `MULTIVARIATE` flag creation (`default_enabled=False` in prod), percentage-split segments, gradual rollout stages (`[0, 10, 25, 50, 75, 100]`), rollback, post-mutation `verify_live_state()` readback, drift precondition capture, and NL feature-request rollout planning (`plan_feature_request_rollout`).
- **Partially Implemented:** SDK code insertion is performed via `pr_agent` patches rather than direct local disk edits.

### C. Experiment Agent (`experiment_agent.py`, `experiment_tools.py` — 10 tools)
- **Implemented:** NL experiment plan drafting (`build_experiment_plan_draft`), Flagsmith capability probing (`flagsmith_probe_experiment_capability`), native Flagsmith experiment creation/start/stop, event summary fetching, pure-Python Beta-Binomial Bayesian analysis (`50,000` MC draws, `Beta(1,1)` prior, `seed=42`, 95% CrI, expected loss), 5-state deterministic recommendations (`Recommend Rollback`, `Reduce Rollout`, `Continue Monitoring`, `Expand Rollout`, `Maintain Current Rollout`), incident confounding investigation, and Category C winner promotion staging.
- **Partially Implemented:** `bayesian.py` compares **Control vs. 1 Treatment**; third variants (e.g., `simplified_checkout` on `#503`) go to `unattributed_events` unless mapped. Flagsmith native `GET /experiments/{id}/results` returns `variants: {}` (`is_final: false`), so ReleaseGuard computes inference from PostgreSQL `experiment_events`.

### D. Identity Explainer (`FlagsmithGovernanceService.explain_identity` + `flagsmith_explain_identity`)
- **Implemented:** Evaluates an identity + traits twice against live Flagsmith Edge `POST /identities/` (`consistent_on_repeat_evaluation`), redacts sensitive traits (`password`, `token`, `secret`, `api_key`, `ssn`, `credit_card`, `authorization`, `cookie` → `[REDACTED]`), returns structured `flag_explanations` + `markdown_summary` table, and explicitly labels `OBSERVED_EDGE_API` states vs. `INFERRED_FROM_EDGE_RESPONSE` rule attributions.
- **Limitation:** Flagsmith Edge API does not return internal segment IDs, so exact matching segment names are inferred rather than directly returned by Edge.

### E. Cleanup Agent (`flag_health.py`, `flag_tools.py`, `pr_tools.py`)
- **Implemented:** Repo-wide AST/TSX code-reference scanning (`scan_flag_health`), 7 deterministic health detectors (`stale`, `unused`, `always_on`, `always_off`, `orphaned`, `duplicate`, `env_drift`), post-promotion dependency checks (`transition_flag_post_promotion` blocking when `<100%` envs remain), real AST/TSX Cleanup Draft PR creation (`POST /api/v1/flag-health/{id}/cleanup-pr`), `409 CLEANUP_PRECONDITION_UNMET` pre-retirement gate while code references remain, and `Category C` Flagsmith flag archival (`CLEANED_UP`).

### F. ReleaseGuard Supervisor (`supervisor.py`)
- **Implemented:** Deterministic `route_specialist()` routing across all 6 hackathon intents, `LangGraph StateGraph` execution with `SqlAlchemyCheckpointSaver`, `MAX_ITERATIONS=12`, Pydantic v2 tool arg validation (`validate_tool_args`), context-scope enforcement (`_check_scope_violation`), `PolicyEngine` interception, LangGraph `interrupt()` on Category B/C approvals, cancellation, and SSE step streaming (`agent_executions` + `agent`).

---

## 5. End-to-End Workflows

| # | Workflow | Entry Point / API | Agents / Services | Approval | Live Verified? |
|---|---|---|---|---|---|
| 1 | NL Release Request → Plan | `POST /api/v1/releases/plan-from-prompt` | `feature_request_planner`, `ReleaseOrchestrator` | Cat A | **Yes** (`live_e2e_audit.py`: `201`, `REL-2026-0005`) |
| 2 | GitHub PR Analysis & 7-Dim Risk | `POST /api/v1/pull-requests/{id}/analyze` | `pr_agent`, `RiskEngine`, `GitHubClient` | Cat A | **Yes** (`phase1_live_proof.py`: PRs `#11`–`#13`) |
| 3 | Risky Code → Flag Recommendation & Draft PR | `POST /api/v1/pull-requests/{id}/draft-pr` | `pr_agent`, `PatchValidator`, `GitHubClient` | Cat B | **Yes** (`phase1_live_proof.py` + `phase2_cleanup_proof.py`) |
| 4 | Create Flagsmith Feature Flag | `POST /api/v1/feature-flags` | `flag_agent`, `FlagsmithClient` | Cat B (non-prod) / C (prod) | **Yes** (`phase2_cleanup_proof.py` + `run_benchmark.py`) |
| 5 | Configure Environments & Rollout % | `POST /api/v1/feature-flags/{id}/rollout` | `flag_agent`, `FlagsmithClient` | Cat B / C | **Yes** (`phase1_live_proof.py`: `0/100/0` & `34/33/33`) |
| 6 | Setup Experiment | `POST /api/v1/experiments/plan`, `/{id}/activate` | `experiment_agent`, `FlagsmithClient` | Cat A (plan) / B / C | **Yes** (Flagsmith `#503`–`#506` + unit/integration tests) |
| 7 | Ingest Events & Compute Metrics | `POST /api/v1/events/ingest`, `GET .../analysis` | `events.py`, `bayesian.py` | `X-Ingest-Key` / Cat A | **Yes** (`phase1_live_proof.py`: `150`/`660`/`720` events) |
| 8 | Generate Rollout Recommendation | `GET /api/v1/experiments/{id}/recommendation` | `recommendations.py`, `experiment_agent` | Cat A | **Yes** (`phase1_live_proof.py`: C/B/A scenarios) |
| 9 | Request Human Approval | `POST /api/v1/experiments/{id}/promote-winner` or `/{id}/toggle` | `PolicyEngine`, `approval_executor` | Cat C (`202`) | **Yes** (`phase1_live_proof.py`, `live_e2e_audit.py`) |
| 10 | Execute Approved Production Action | `POST /api/v1/approvals/{id}/approve` | `approval_executor`, `FlagsmithClient` | Cat C (non-self) | **Yes** (Dev `#503` & `checkout_v2` prod verified) |
| 11 | Verify Final State via Readback | `verify_live_state()` | `FlagsmithClient` (Mgmt + Edge) | Auto post-exec | **Yes** (`matches: true`) |
| 12 | Detect Configuration Drift | `execute_approval_request()` | `approval_executor` | Auto pre-exec | **Yes** (`live_e2e_audit.py`: `409 APPROVAL_REVALIDATION_FAILED`) |
| 13 | Explain Identity Evaluation | `POST /api/v1/flagsmith/identities/explain` | `FlagsmithGovernanceService`, `flag_agent` | Cat A | **Yes** (`live_e2e_audit.py`: `11` flags, `[REDACTED]`) |
| 14 | Detect Stale Flags & Cleanup Draft PR | `POST /api/v1/flag-health/scan`, `/{id}/cleanup-pr` | `flag_health.py`, `pr_agent`, `GitHubClient` | Cat A / B | **Yes** (`phase2_cleanup_proof.py`: Draft PR `#17`) |
| 15 | Retire / Archive Flag Safely | `POST /api/v1/flag-health/{id}/request-delete` | `PolicyEngine`, `FlagsmithClient` | `409` gate → Cat C | **Yes** (`phase2_cleanup_proof.py`: `cleaned_up`, `is_archived: true`) |

---

## 6. Complete API Reference

All 29 routers are mounted under `/api/v1` (`backend/app/api/v1/__init__.py`) except `/health*` (`system_router`).

| Group | Router Prefix | Key Endpoints | Auth / Policy |
|---|---|---|---|
| **System & Health** | `/`, `/api/v1/system`, `/api/v1/dashboard` | `GET /health`, `GET /health/live`, `GET /health/ready`, `GET /api/v1/dashboard/overview`, `/summary`, `/metrics`, `/charts`, `/activity`, `/pending-actions`, `GET /api/v1/system/health`, `/integrations`, `/workers`, `/scheduler` | Public health; Operator for dashboard/system |
| **Auth & Users** | `/api/v1/auth` | `GET /status`, `POST /login`, `POST /logout`, `GET /me`, `GET /users`, `POST /users`, `GET /github/start`, `POST /github/callback` | Public login/status; Admin for `/users` |
| **Repositories** | `/api/v1/repositories` | `GET ""`, `POST ""`, `GET /{id}`, `DELETE /{id}`, `POST /{id}/scan-flags` | Operator; Developer+ for writes |
| **Pull Requests & Code Changes** | `/api/v1/pull-requests`, `/api/v1/code-changes` | `POST /repositories/{id}/pull-requests/sync`, `GET ""`, `GET /{id}`, `POST /{id}/analyze`, `POST /{id}/draft-pr`, `GET /code-changes/{id}`, `POST /code-changes/{id}/validate` | Cat A (read/analyze), Cat B (Draft PR) |
| **Feature Flags & Flag Health** | `/api/v1/feature-flags`, `/api/v1/flag-health` | `GET ""`, `POST /sync`, `POST ""`, `POST /nl-command`, `POST /{id}/toggle`, `/{id}/rollout`, `/{id}/rollback`, `GET /flag-health`, `POST /scan`, `POST /{id}/cleanup-pr`, `POST /{id}/request-delete` | Cat A (reads/scan), Cat B (non-prod), Cat C (prod / delete) |
| **Flagsmith Hub** | `/api/v1/flagsmith` | `GET /command-center`, `GET /catalog`, `POST /catalog/provision`, `POST /identities/explain`, `POST /targeting/apply`, `POST /experiments/{id}/run-test-harness` | Cat A (`explain`), Cat B (non-prod), 403 prod harness |
| **Experiments & Events** | `/api/v1/experiments`, `/api/v1/events` | `GET ""`, `POST /plan`, `POST /{id}/activate`, `POST /{id}/stop`, `GET /{id}/analysis`, `GET /{id}/recommendation`, `POST /{id}/refresh-flagsmith-results`, `POST /{id}/promote-winner`, `POST /events/ingest` (`X-Ingest-Key`), `GET /events/summary`, `GET /events/stream` (SSE) | Cat A (analysis/rec), Cat C (`promote-winner`), `X-Ingest-Key` (`ingest`) |
| **Releases** | `/api/v1/releases` | `GET /overview`, `GET ""`, `POST ""`, `POST /plan-from-prompt`, `GET /{id}`, `POST /{id}/advance`, `GET /{id}/report`, `GET /{id}/report/export` | Cat A (`plan-from-prompt`, read), lifecycle gates |
| **Progressive Delivery** | `/api/v1/rollouts` | `GET ""`, `POST ""`, `GET /{id}`, `POST /{id}/advance`, `POST /{id}/pause`, `POST /{id}/rollback` | Cat B (non-prod), Cat C (prod) |
| **Agent & Command Center** | `/api/v1/agent`, `/api/v1/agent-executions` | `GET/POST /sessions`, `POST /sessions/{id}/messages`, `GET /tasks/{id}`, `POST /tasks/{id}/cancel`, `GET /tasks/{id}/stream` (SSE), `GET /agent-executions/overview`, `/stream`, `/{id}`, `/pause`, `/resume`, `/cancel`, `/retry` | Operator / Developer+ |
| **Approvals & Audit** | `/api/v1/approvals`, `/api/v1/audit-logs` | `GET /approvals`, `GET /{id}`, `POST /{id}/approve`, `POST /{id}/reject`, `GET /audit-logs` | Approver (`requested_by_id != decided_by_id` for Cat C) |
| **Governance & Intelligence** | `/api/v1/metrics`, `/benchmarks`, `/risk-*`, `/intelligence`, `/organization`, `/dx`, `/schedules`, `/notifications`, `/settings`, `/integrations` | DORA metrics, `BenchmarkRun`, 7-dim risk engine, repo intelligence profiles, multi-repo dependency graph, GitHub webhooks/check runs, cron schedules, notifications, workspace settings | Operator / Admin |

---

## 7. Frontend Documentation

### Control Plane (`frontend/`, Next.js 16.4.6 + React 19.3.0 + Dark/Light Neumorphism)
- **Guided 6-Screen Flow (`DemoPathBar.tsx`)**:
  1. `/dashboard`: Central Release Workspace, KPI cards, Charts A–F, NovaShop Demo Mode card.
  2. `/command-center` (+ `/command-center/[executionId]`): **Ask ReleaseGuard AI** NL prompt bar, 6-intent quick-launchers, live SSE execution cards (`ANALYZING / EXECUTING`, `AWAITING_APPROVAL`, `VERIFIED`, `BLOCKED`, `FAILED`).
  3. `/pull-requests`: PR list, 7-dim risk breakdown, flag opportunities, `CodeDiffViewer`, Draft PR trigger.
  4. `/flagsmith` & `/experiments`: Live Flagsmith `#56055` catalog, segments, Identity Variation Explainer, Bayesian Posterior Charts, guardrail breach & insufficient-data badges (`EvidenceBadge.tsx` with 6 classes).
  5. `/approvals` & `/progressive-delivery` (+ `/[rolloutId]`): Category C approval queue (`ApprovalActionCard`), staged canary rollouts.
  6. `/releases` (+ `/releases/[id]`) & `/flag-health`: 9-stage Visual Release Lifecycle, Screen 6 Cleanup Draft PR & retirement gate.
- **Additional Advanced Pages (Sidebar Drawer)**: `/agent`, `/feature-flags`, `/repositories`, `/risk-intelligence`, `/intelligence`, `/organization`, `/metrics`, `/notifications`, `/schedules`, `/integrations`, `/audit-logs`, `/system-health`, `/settings`, `/shared/[token]`.
- **Verification**: All `22` top-level routes + `novashop:/` (`23/23`) returned `HTTP 200` in live check; `32/32` routes built cleanly in `next build`.
- **Simulated / Estimated UI Elements**: NovaShop Demo Mode (`DemoSimulator`) and Benchmark manual baselines are explicitly badged `Simulated` or `Estimated` via `EvidenceBadge`.

### NovaShop Demo Storefront (`demo-app/frontend/`, `:3001`)
- **Features**: Product catalog, cart, Flagsmith JS SDK + Python SDK checkout (`CheckoutV1Form` vs `CheckoutV2Express`), **Shopper Login Modal (`ShopperLoginModal.tsx`)** with persona quick-fills (`shopper_42`, `alex@novashop.demo`, `beta@novashop.demo`, `enterprise@novashop.demo`), `SimulatorBar`, and `TelemetryInspector`.

---

## 8. Technology Stack and Dependencies

| Layer | Technology / Library | Version | Location | Purpose | Core / Optional |
|---|---|---|---|---|---|
| **Backend API** | Python / FastAPI / Uvicorn | `3.14` / latest | `backend/` | Async REST API + SSE | Core |
| **ORM & Migrations** | SQLAlchemy 2.0 / Alembic / asyncpg | `>=2.0` | `backend/app/models/`, `alembic/` | PostgreSQL 16 + SQLite fallback | Core |
| **AI & Orchestration** | `google-genai` / `langgraph` | latest | `backend/app/agents/` | `gemini-3.5-flash-lite` (default, `AFC=Disabled`), `StateGraph` | Core |
| **Feature Flags** | `flagsmith` / `@flagsmith/flagsmith` | `^12.6.0` (JS) | `backend/`, `demo-app/` | Mgmt v1/v2, Edge API, Python & JS SDKs | Core |
| **Security** | `cryptography` (Fernet) | latest | `backend/app/core/security.py` | Token encryption, HMAC JWT, `SHA-256` action hashes | Core |
| **Frontend** | Next.js / React / Tailwind / Recharts | `16.4.6` / `19.3.0` / `4.3.3` / `3.11.1` | `frontend/`, `demo-app/frontend/` | Control Plane UI & NovaShop Storefront | Core |
| **Testing** | `pytest` / `vitest` / `eslint` / `tsc` | `3.2.7` (Vitest) | `backend/tests/`, `demo-app/tests/`, `frontend/__tests__/` | Automated verification | Dev/Test |

**Gemini Model Selection**: Configured via `GEMINI_MODEL` env var (`backend/app/core/config.py:58`, default `"gemini-3.5-flash-lite"`), persisted per workspace in `workspace_settings.gemini_model` (Alembic `0015_gemini_35_default`), editable in `/settings` (`gemini-3.5-flash-lite`, `gemini-3.8-flash`, `gemini-3.1-flash-lite`), with automatic fallback in `gemini_client.py:354-356`.

---

## 9. Hardcoded Values, Configuration, and Mock Data

> **Security Note:** No actual API keys, passwords, or tokens are printed below.

| Value / Configuration | File and Location | Current Behavior | Hardcoded or Configurable? | Risk / Impact | Recommended Action |
|---|---|---|---|---|---|
| `REPO_OWNER="Pravin98651"`, `REPO_NAME="ReleaseGaurd-AI"` | `backend/scripts/phase1_live_proof.py:58-59`, `phase2_cleanup_proof.py:45-46` | Targets proof repo for live E2E scripts | Hardcoded in proof scripts | **Low** (demo scripts only; main app uses `repositories` table) | Accept `--repo` CLI flag if reused |
| `56055` fallback project ID | `phase1_live_proof.py:882`, `phase2_cleanup_proof.py:173` | Falls back to `56055` if `FLAGSMITH_PROJECT_ID` unset | Configurable via env var, hardcoded fallback | **Low** (proof scripts only) | Require `FLAGSMITH_PROJECT_ID` |
| `TARGET_EXP_ID_FS="503"` | `phase1_live_proof.py:61` | Hardcodes Flagsmith `#503` (`checkout_experience_v2`) | Hardcoded in proof script | **Low** (demo target) | Parameterize via CLI flag |
| `REVIEWER_EMAIL="reviewer@releaseguard.local"`, fallback password | `phase1_live_proof.py:71-73`, `phase2_cleanup_proof.py:49-51` | Creates/logs in independent reviewer (`PHASE1_REVIEWER_PASSWORD` env override) | Partially configurable | **Medium** (dev proof only) | Keep out of prod; rotate env password |
| `AUTH_OPERATOR_EMAIL="operator@releaseguard.local"` | `backend/app/core/config.py:87`, `frontend/components/AuthGate.tsx:23` | Pre-fills operator email in Sign-In form | Configurable on backend; pre-filled in UI | **Low** | Clear pre-fill in production builds |
| `SECRET_KEY="change-me-..."`, `EVENT_INGEST_KEY="dev-ingest-key-..."` | `backend/app/core/config.py:41,81,102`, `.env.example` | Insecure dev defaults when env vars unset | Configurable via `.env` | **Critical** if deployed to prod without override | Enforce startup rejection in `APP_ENV=production` |
| `ENCRYPTION_KEY` deterministic derivation | `backend/app/core/config.py:19-22,115-130` | Derives Fernet key from `SECRET_KEY` in dev; raises `ValueError` in `production` | Configurable; blocked in prod | **Low** (safe dev ergonomics, blocked in prod) | Always set explicit `ENCRYPTION_KEY` in prod |
| `GEMINI_MODEL="gemini-3.5-flash-lite"` + fallback list | `config.py:58`, `gemini_client.py:245,354-356`, `settings/page.tsx:48-50` | Default model + 3-model fallback list | Configurable via env + `/settings` | **Low** | Update list when models rotate |
| `BAYESIAN_MC_SAMPLES=50000`, `SEED=42`, `MIN_EXPOSURES=100` | `config.py:78-80`, `bayesian.py:22-26` | Statistical defaults & guardrail thresholds | Configurable via env + workspace/exp settings | **Low** | Tunable per experiment |
| `localhost:8000` / `localhost:3000` / `localhost:3001` | `config.py:40,92-101`, `demo-app/backend/app/config.py:18-20` | Default local URLs (`docker-compose.yml` overrides `demo-backend` → `http://backend:8000`) | Configurable via env | **Medium** if deploying remotely without env overrides | Set `NEXT_PUBLIC_*` & `CORS_ORIGINS` in prod |
| `_SCENARIO_RATES` synthetic conversion rates | `demo-app/backend/app/simulator.py:16-49`, `flagsmith_service.py:528-553` | Deterministic synthetic cohorts (`synthetic_test_traffic: True`) | Intentionally fixed for demo | **Low** (explicitly labeled `Simulated`) | Never use as production analytics |
| `FLAG_CATALOG` (10 flags) & `TARGETING_PRESETS` (3 segments) | `backend/app/services/flagsmith_service.py:57-258` | Governs NovaShop & ReleaseGuard capability flags | Intentionally fixed demo catalog | **Low** | Extendable via `/api/v1/feature-flags` |

---

## 10. Database and Data Management

- **Engine**: PostgreSQL 16 (`releaseguardai-postgres-1`, `73` relations: `72` application tables + `alembic_version`) in Docker; SQLite (`aiosqlite`) fallback for local/pytest runs.
- **Alembic Migration Chain (`0001` → `0015`, single linear head `0015_gemini_35_default`)**:
  - `0001_initial_schema` (15 core tables) → `0002_auth_rbac_fields` → `0003_scheduling` → `0004_notifications` → `0005_release_lifecycle` → `0006_agent_command_center` → `0007_intelligent_release_risk` → `0008_progressive_delivery` → `0009_release_intelligence` → `0010_dx_integration` → `0011_multi_repo_intelligence` → `0012_productivity_benchmarks` → `0013_bigint_github_ids` (widens GitHub 64-bit IDs to `BigInteger`) → `0014_flag_lifecycle` (`lifecycle_status` + `lifecycle_details` + index) → `0015_gemini_35_default`.
- **Persistence & Deduplication**:
  - `experiment_events` deduplicates by `event_id` on ingest and via `IntegrityError` savepoints.
  - `approvals` stores `action_hash` (`SHA-256`), `expected_precondition` JSON, `expires_at` (`900s`), and atomic `PENDING → EXECUTING → EXECUTED` status.
  - `audit_logs` records immutable actor, `policy_category`, `event_action`, `resource_id`, `environment_name`, and `status`.

---

## 11. Security, Approvals, and Safety Mechanisms

- **Authentication & RBAC**: HMAC-SHA256 JWT (`rg_session` `HttpOnly` cookie + `Authorization: Bearer`), `token_version` invalidation, `ADMIN` / `RELEASE_MANAGER` / `DEVELOPER` / `VIEWER` roles. `REQUIRE_AUTH` is enforced automatically when `APP_ENV=production` (`validate_startup_auth` in `config.py`).
- **PolicyEngine (`policy_engine.py`)**:
  - `FORBIDDEN` (`403`): `github.merge_pr`, `github.force_push`, `github.push_main`, `policy.bypass_hash`, `fs.modify_host`.
  - `Category A`: Read/analyze/plan (`flagsmith_explain_identity`, `plan_feature_request_rollout`, `scan_flag_health`, Bayesian analysis).
  - `Category B`: Non-production flag mutations & Draft PRs (`draft=True`).
  - `Category C`: **All** `production` mutations, rollouts, rollbacks, flag deletions/archivals, and `promote_experiment_winner`.
- **Historical Security Bug Fixed (`AUD-001`)**: Live audit testing discovered `and operator.role.value != "admin"` in `backend/app/api/v1/approvals.py` allowed `ADMIN` users to self-approve Category C requests. Removed that exemption, added `test_admin_cannot_self_approve_category_c`, and verified `403 SELF_APPROVAL_FORBIDDEN` live.

| Security Scenario | Expected Behavior | Actual Implementation | Test Evidence | Status |
|---|---|---|---|---|
| Unauthenticated API access | `401` rejected | `HTTP 401` on `/api/v1/repositories` | `live_e2e_audit.py` | **PASS** |
| Production flag toggle | `202` Category C approval required | Queues `Approval` with `expected_precondition` | `live_e2e_audit.py` (`202`) | **PASS** |
| Self-approval (incl. `ADMIN`) | `403 SELF_APPROVAL_FORBIDDEN` | Rejects `requested_by_id == operator.id` | `live_e2e_audit.py` (`403`) + `test_admin_cannot_self_approve_category_c` | **PASS** |
| Approval replay | `409 Conflict` | Single-use atomic status transition | `phase1_live_proof.py` (`409`) | **PASS** |
| External state drift | `409 APPROVAL_REVALIDATION_FAILED` | Compares live Flagsmith state vs precondition | `live_e2e_audit.py` (`409`) | **PASS** |
| Sensitive trait redaction | Secrets masked | `[REDACTED]` for `password`/`token`/`secret` | `live_e2e_audit.py` + `test_hackathon_integration.py` | **PASS** |

---

## 12. Testing, Verification, and Actual Results

| Component / Capability | Test Type | Expected Result | Actual Result | Evidence | Status |
|---|---|---|---|---|---|
| **Backend Suite** (`pytest`) | Unit + Local Integration | All pass | **`172 passed`**, `0 failed` | `docs/RELEASEGUARD_AUDIT_EVIDENCE/backend_pytest.txt` | **PASS** |
| **Demo App Suite** (`pytest`) | Unit + API Integration | All pass | **`16 passed`**, `0 failed` | `docs/RELEASEGUARD_AUDIT_EVIDENCE/demo_pytest.txt` | **PASS** |
| **Frontend Checks** (`tsc`, `eslint`, `vitest`) | Static + Mocked UI | All pass | `tsc` & `eslint` exit `0`; **`33 passed`** (`11` files) | `docs/RELEASEGUARD_AUDIT_EVIDENCE/frontend_vitest.txt` | **PASS** |
| **Frontend Docker Build** (`next build`) | Production Build | `32/32` routes | `32/32` routes built, `23/23` `HTTP 200` | `live_e2e_evidence.json` | **PASS** |
| **Phase 1 Live Proof** (`--runs 3`) | Live GitHub + Flagsmith + Gemini | `3/3` repeatable runs | `3/3` passed, `OPEN_GITHUB_PRS: 0` | `docs/phase1-live-proof-report.md` | **PASS** |
| **Phase 2 Cleanup Proof** | Live GitHub + Flagsmith Dev | Draft PR + `409` gate + archive | Draft PR `#17`, `409` gate, `cleaned_up` | `docs/phase2-cleanup-proof-report.md` | **PASS** |
| **Live E2E System Audit** | Live Docker + Flagsmith + Gemini | All gates & routes pass | `23/23` routes `200`, `403`, `409`, `completed` | `docs/RELEASEGUARD_AUDIT_EVIDENCE/live_e2e_evidence.json` | **PASS** |

---

## 13. Performance and Benchmark Results

- **Command:** `backend\.venv\Scripts\python.exe backend\scripts\run_benchmark.py --workflow flag_setup --environment development --trials 3 --require-live`
- **Operation Measured:** Automated Flagsmith environment validation, flag provisioning, targeting configuration, and ephemeral cleanup (`VERIFIED_MEASURED`).
- **Results (`3` live trials):**
  - **Mean:** `5.7719 s` (`5.5493s`, `6.6380s`, `5.1283s`)
  - **Median:** `5.5493 s`
  - **P95:** `6.5291 s`
- **Manual Baseline:** `1200.0 s` (**`ESTIMATED`**, not measured). Because `n = 3` and the manual baseline is estimated, this demonstrates fast automated execution rather than a statistically validated industry benchmark.

---

## 14. Demo Application and Demonstration Readiness

**NovaShop** (`demo-app/` at `:3001` / `:8001`) demonstrates real Flagsmith JS & Python SDK evaluations for `checkout_v2`, `checkout_experience_v2`, `recommendation_engine_v2`, `smart_product_search`, `new_payment_flow`, and kill switches (`enable_ai_recommendations`, `enable_payment_v2`, `enable_new_search_backend`), plus a Neumorphic `ShopperLoginModal` for binding shopper personas/traits. All simulated batches carry `synthetic_test_traffic: True`.  
**Readiness:** All 5 hackathon capabilities are live-verified and demonstrable via `docs/FLAGSMITH_HACKATHON_REQUIREMENTS_DEMO.md` and `docs/HACKATHON_VIDEO_SCRIPT.md`; only the final 3-minute screen recording remains.

---

## 15. Current Limitations and Incomplete Functionality

1. **Two-Arm Bayesian Scope**: `bayesian.py` compares 1 Control vs. 1 Treatment; 3-arm flags (`#503`) exclude the 3rd arm into `unattributed_events`.
2. **Flagsmith Native Results Warehouse Lag**: `GET /experiments/503/results` returns `variants: {}` (`is_final: false`); ReleaseGuard runs inference on PostgreSQL `experiment_events`.
3. **Synthetic Demo Traffic**: NovaShop's simulator generates synthetic cohorts (`synthetic_test_traffic: True`), not real production shoppers.
4. **Estimated Manual Benchmark Baselines**: `1200.0 s` manual baseline is `ESTIMATED`; `n = 3` automated trials is a small sample.
5. **Demo Shopper Auth**: NovaShop `/api/auth/login` is an identity-binding mechanism for Flagsmith targeting, not production OAuth.
6. **Single-Repo / Single-Org Focus in Live Proofs**: Multi-repo models exist (`0011_multi_repo_intelligence`), but live E2E proofs target `Pravin98651/ReleaseGaurd-AI` and Flagsmith `#56055`.
7. **Sequential Uninterrupted Demo Recording**: Individual workflows and multi-step E2E proofs are verified, while the 3-minute continuous video recording is pending.

---

## 16. Future Improvements and Prioritized Roadmap

| Priority | Improvement | Current Gap | Files / Modules Affected | Required Work | Acceptance Criteria |
|---|---|---|---|---|---|
| **P1** | Multi-Arm (>2) Bayesian Support | Pairwise only; 3rd arm unattributed | `backend/app/analytics/bayesian.py`, `experiments.py` | Generalize Dirichlet-Multinomial / pairwise-vs-control posteriors | All 3 arms of `#503` scored simultaneously |
| **P1** | Native Flagsmith Experiment Ingestion Sync | `GET /experiments/503/results` returns empty `variants` | `demo-app/backend/app/telemetry.py`, `flagsmith_client.py` | Align Flagsmith `track_event` identity/metric schema with warehouse | Native Flagsmith results populate `variants` |
| **P2** | Parameterize Proof Scripts | Hardcoded repo/project IDs in `scripts/` | `backend/scripts/phase1_live_proof.py`, `phase2_cleanup_proof.py` | Add `--repo` / `--flag-key` CLI flags | Scripts run on any connected repo/project |
| **P2** | Multi-Trial Manual Baseline Study | Manual baselines are `ESTIMATED` | `backend/app/services/benchmark_service.py`, `docs/` | Record timed human baselines across >=5 trials | Reproducible measured vs. measured comparison |
| **P3** | Production Observability & OTel | Structured JSON logs & `/health` only | `backend/app/main.py`, `docker-compose.yml` | Add OpenTelemetry tracing & Prometheus metrics | Traces exported for LangGraph + Flagsmith calls |

---

## 17. Setup, Installation, and Execution Guide

```bash
# 1. Configure environment (never commit .env)
cp .env.example .env
# Set GEMINI_API_KEY, SECRET_KEY, ENCRYPTION_KEY, FLAGSMITH_*, GITHUB_PAT, AUTH_OPERATOR_*

# 2. Start all 5 Docker services (PostgreSQL 16 + Alembic 0001-0015 + Apps)
docker compose up -d --build

# 3. Access URLs
# Control Plane UI:   http://localhost:3000/dashboard
# Command Center:     http://localhost:3000/command-center
# Backend API & Docs: http://localhost:8000/docs
# NovaShop Demo UI:   http://localhost:3001/
# NovaShop API:       http://localhost:8001/api/health

# 4. Run Automated Test Suites
backend\.venv\Scripts\pytest.exe -q backend\tests
$env:PYTHONPATH="demo-app/backend"; backend\.venv\Scripts\pytest.exe -q demo-app\tests
cd frontend; npx tsc --noEmit; npm run lint; npx vitest run
```

**Troubleshooting**:
- `USER_INACTIVE_OR_MISSING`: Refresh browser (`/api/v1/auth/status` clears stale `rg_session` cookies and shows `AuthGate` sign-in).
- `socket.gaierror` on host scripts: Set `$env:DATABASE_URL="postgresql+asyncpg://releaseguard:releaseguard@localhost:5432/releaseguard"` when running host Python scripts against Docker Postgres.

---

## 18. Final Project Status and Honest Assessment

- **Built & Verified**: Unified LangGraph Supervisor (`3` specialists, `36` manual tools), GitHub Draft PR & 7-dim risk analysis, Flagsmith v1/v2 + Edge + Identity Explainer, pure-Python Bayesian Beta-Binomial + guardrail engine, Category C non-self-approval (`AUD-001` fixed), drift detection (`409`), AST/TSX Cleanup Draft PRs + `409` retirement gate, Neumorphic Control Plane + NovaShop storefront, and `221/221` passing automated tests.
- **Partially Implemented**: Multi-arm (>2) Bayesian comparison (`bayesian.py`) and Flagsmith native warehouse conversion aggregation (`GET /experiments/503/results`).
- **Completion Math**: Out of `15` audited core capabilities (`docs/RELEASEGUARD_FEATURE_CHECKLIST.md`), `13` are `PASS` (`1.0` each) and `2` are `PARTIAL` (`0.5` each):
  - Strict `PASS` rate: `13 / 15 = 86.7%`
  - Weighted completion: `(13 + 0.5 × 2) / 15 = 93.3%`
- **Overall Assessment**: **READY WITH LIMITATIONS** — Safe and credible to demonstrate live for the Flagsmith Hackathon; not yet hardened for unassisted multi-tenant production deployment without addressing P1/P2 roadmap items.


---

## Flagsmith CLI v2, Official MCP Server & Optional Self-Hosted Extension

- **Flagsmith CLI v2 (`backend/app/integrations/flagsmith_cli.py`)**: Pinned `flagsmith` v2.0.0 binary installed in `backend/Dockerfile` (`USER appuser`). Executes allowlisted read/evaluate commands via `subprocess.run(..., shell=False)` with timeout, output byte cap, JSON parsing, and secret scrubbing.
- **Official Flagsmith MCP Server (`backend/app/integrations/flagsmith_mcp.py`)**: Connects over Streamable HTTP to `https://mcp.flagsmith.com` (or configurable `FLAGSMITH_SELF_HOSTED_MCP_URL`) using `Authorization: Api-Key <token>`, discovers 54 tools progressively, validates arguments against dynamic `inputSchema`, enforces per-agent allowlists (`MCP_AGENT_ALLOWLISTS`), gates mutating tools via `PolicyEngine`, and writes `AuditLog` entries.
- **Unified Gateway (`backend/app/integrations/flagsmith_gateway.py`)**: Routes operations across `rest` (default deterministic path), `cli`, and `mcp` with idempotency deduplication, drift checks, `verify_live_state()`, and no silent downgrade on failure.
- **Optional Self-Hosted Deployment (`docker-compose.flagsmith-local.yml`, `infrastructure/flagsmith/`)**: Independent `flagsmith/flagsmith:latest` + `flagsmith-postgres` stack on port `8200`, isolated from ReleaseGuard's PostgreSQL and Cloud credentials via `FLAGSMITH_DEPLOYMENT_MODE=self_hosted`.
- **Observability (`GET /api/v1/integrations/flagsmith/observability`, `/integrations`)**: Reports live status (`healthy`, `disabled`, `misconfigured`, `unavailable`) across Management REST, CLI v2, and MCP.

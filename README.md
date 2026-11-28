<div align="center">

# ReleaseGuard AI

**Your Autonomous AI Release Engineer — From Pull Request to Safe Production Release.**

[![Python 3.14](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Flagsmith](https://img.shields.io/badge/Flagsmith-Feature_Flags_%26_Experiments-6633FF)](https://www.flagsmith.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-StateGraph_Supervisor-1C3C3C)](https://www.langchain.com/langgraph)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

ReleaseGuard AI closes the gap between **GitHub Pull Requests**, **Flagsmith Feature Flags & Experiments**, **Deterministic Bayesian Release Decisioning**, **Human-in-the-Loop Policy Governance**, **Progressive Delivery**, and **Automated Flag Cleanup**.

> Built for the **WeMakeDevs Flagsmith Hackathon — Track 02 (AI Agents and Feature Flags)**.  
> **Demo Video:** *Pending recording/upload — insert final URL here (`<DEMO_VIDEO_URL>`)* · **3-Minute Script & Checklist:** [`docs/HACKATHON_VIDEO_SCRIPT.md`](docs/HACKATHON_VIDEO_SCRIPT.md)

</div>

![ReleaseGuard AI Dashboard](docs/screenshots/01-dashboard.png)

---

## Table of Contents

- [1. Hero & Overview](#releaseguard-ai)
- [2. The Problem](#2-the-problem)
- [3. The Complete Workflow](#3-the-complete-workflow)
- [4. Three-Minute Demo](#4-three-minute-demo)
- [5. How We Used Flagsmith](#5-how-we-used-flagsmith)
- [6. AI Agents and Safety](#6-ai-agents-and-safety)
- [7. Bayesian Decision Engine](#7-bayesian-decision-engine)
- [8. Feature-Flag Cleanup](#8-feature-flag-cleanup)
- [9. Architecture](#9-architecture)
- [10. Quick Start](#10-quick-start)
- [11. Verification and Evidence](#11-verification-and-evidence)
- [12. Core vs. Extended Map](#12-core-vs-extended-map)

---

## 2. The Problem

Modern engineering teams ship fast, but production releases still break at the seams between six disconnected tools:

1. **Code Review**: Risky checkout or payment changes slip into `main` without runtime protection.
2. **Feature-Flag Creation**: Wrapping code in flags manually is tedious and error-prone.
3. **Experimentation**: Teams deploy A/B tests without minimum sample gates or automated guardrail monitoring.
4. **Release Decisions**: Promoting winners is guesswork—or worse, an uncontrolled AI agent mutates production silently.
5. **Progressive Delivery**: Canary rollouts lack automated consecutive-breach pausing and rollback staging.
6. **Feature-Flag Cleanup**: Stale flags and dead code branches accumulate indefinitely after an experiment concludes.

**ReleaseGuard AI** unifies all six stages in one fail-closed control plane where **Gemini** reasons, **Python math** decides, **PolicyEngine** gates every mutation, and **Flagsmith + GitHub** execute verified changes.

---

## 3. The Complete Workflow

```mermaid
flowchart LR
    PR["GitHub PR"] --> AI["AI Risk Analysis (7-Dim)"]
    AI --> FS["Flagsmith Flag & Draft PR"]
    FS --> EXP["Experiment (NovaShop + Edge)"]
    EXP --> BAYES["Bayesian Decision & Guardrails"]
    BAYES --> GATE["Human Approval (Category C)"]
    GATE --> PD["Progressive Delivery (1% -> 100%)"]
    PD --> CLEAN["Cleanup Draft PR & Retirement"]
```

---

## 4. Three-Minute Demo

Follow the 6-screen `DemoPathBar` (`frontend/components/DemoPathBar.tsx`) or the full script in [`docs/HACKATHON_VIDEO_SCRIPT.md`](docs/HACKATHON_VIDEO_SCRIPT.md):

| Time | Screen & Route | Action |
| :---: | :--- | :--- |
| **0:00–0:20** | **Dashboard** (`/dashboard`) | Select repo + PR, enter natural-language release objective, launch AI Release Workflow. |
| **0:20–0:45** | **GitHub PR Analysis** (`/pull-requests`) | Inspect 7-dimension risk findings, Flagsmith flag recommendations, `PatchValidator` checks, and Draft PR (`draft=True`). |
| **0:45–1:15** | **Flagsmith Hub & NovaShop** (`/flagsmith`, `:3001`) | Inspect live Flagsmith Project `#56055` flags (including `#506` `new_payment_flow`), segments, Identity Variation Explainer, and NovaShop live evaluation. |
| **1:15–1:45** | **Experiments** (`/experiments`) | Inspect Flagsmith Native `/results/` + local Beta-Binomial reconciliation on `#506` (`control` vs `express_token_v2`) across Insufficient Data (`409`), Guardrail Breach (`409`), and Winning Variant (`202`). |
| **1:45–2:15** | **Approvals** (`/approvals`) | Request Category C promotion as Operator; approve as independent Reviewer (`requested_by_id != decided_by_id`). |
| **2:15–2:40** | **Progressive Delivery** (`/progressive-delivery`) | Track staged canary rollout (`1% -> 100%`) and live Flagsmith `verify_live_state()` readback. |
| **2:40–3:00** | **Release Report & Cleanup** (`/releases/[id]`) | Generate AST/TSX Cleanup Draft PR (`draft=True`), verify `409` pre-retirement gate, and retire flag safely. |

---

## 5. How We Used Flagsmith

### What Flagsmith Does vs. What ReleaseGuard Does

| Responsibility | Flagsmith (System of Record & Runtime) | ReleaseGuard AI (Governance & Control Plane) |
|---|---|---|
| **Flag Storage & Versioning** | Stores flags, multivariate options, v2 draft/live versions, tags, and descriptions. | Syncs catalog (`FLAG_CATALOG`), validates changes, and writes lifecycle state back to tags/description. |
| **Runtime Evaluation** | Evaluates identities at the Edge (`edge.api.flagsmith.com`) and via JS/Python SDKs. | Reads live Edge + Management state (`verify_live_state()`) and explains identity evaluations. |
| **Targeting & Rollouts** | Hosts trait segments (`rg_internal_testers`, etc.) and percentage split allocations. | Plans Stage 0 segment overrides + progressive canary stages (`1% -> 100%`) with guardrail pauses. |
| **Experimentation** | Tracks SDK exposures/conversions (`events.api.flagsmith.com`) and computes native `/results/`. | Runs pure-Python Beta-Binomial posteriors, enforces `min_exposures=100` + guardrails, and reconciles with Flagsmith native results. |
| **Safety & Governance** | Executes flag/experiment state changes when authorized via Management API. | Enforces `PolicyEngine` (A/B/C/FORBIDDEN), non-self-approval, drift detection (`409`), and fail-closed agent kill switch. |
| **Code & Cleanup** | Archives retired flags once safe. | Analyzes GitHub PRs (7-dim risk), generates AST/TSX Cleanup Draft PRs (`draft=True`), and blocks archival (`409`) while code references exist. |

Below is the honest verification status of each Flagsmith capability against **Flagsmith Cloud Project `#56055`** (`Development #120019`, `Staging #120029`, `Production #120020`). For full evidence and limitations, see [`docs/INTEGRATION_VERIFICATION_MATRIX.md`](docs/INTEGRATION_VERIFICATION_MATRIX.md):

| Capability | Verification Status | Implementation Details | Source Path |
|---|---|---|---|
| **Feature Flags (`STANDARD` & Kill Switches)** | `Live-verified` | 10 catalog flags (`checkout_v2`, kill switches, capability flags) synced with explicit per-flag safe fallbacks. | [`backend/app/services/flagsmith_service.py`](backend/app/services/flagsmith_service.py), [`demo-app/backend/app/features.py`](demo-app/backend/app/features.py) |
| **Multivariate Flags** | `Live-verified` | `checkout_experience_v2` (`#304842`), `recommendation_engine_v2` (`#304844`), `smart_product_search` (`#304845`), `new_payment_flow` (`#304846`) with `multivariate_feature_state_values` ID preservation. | [`backend/app/integrations/flagsmith_client.py`](backend/app/integrations/flagsmith_client.py) |
| **Environment Management (v1 + v2 Versioning)** | `Live-verified` | Inspects `use_v2_feature_versioning` per environment, creates draft versions, publishes `live_from`, and protects `production` behind `Category C` approval. | [`backend/app/integrations/flagsmith_client.py`](backend/app/integrations/flagsmith_client.py), [`backend/app/services/policy_engine.py`](backend/app/services/policy_engine.py) |
| **Identity Targeting & Segments** | `Live-verified` | Trait segments (`rg_internal_testers`, `rg_qa_and_beta`, `rg_returning_enterprise`) + Identity Variation Explainer (`POST /identities/`). | [`backend/app/api/v1/flagsmith_hub.py`](backend/app/api/v1/flagsmith_hub.py) |
| **Edge Evaluation** | `Live-verified` | Live Flagsmith Edge API (`https://edge.api.flagsmith.com/api/v1/`) + Flagsmith JS & Python SDKs in NovaShop. | [`demo-app/backend/app/flagsmith_service.py`](demo-app/backend/app/flagsmith_service.py), [`demo-app/frontend/`](demo-app/frontend/) |
| **Experiment Configuration & Native Results** | `Live-verified` | Creates/starts/stops Flagsmith native experiments (`#506` main 2-arm demo on `payment_completed`; `#503`–`#505` extended), polls `/results/` & `/results/refresh/`, and reconciles native `chance_to_win` with local Beta-Binomial posteriors. | [`backend/app/agents/tools/experiment_tools.py`](backend/app/agents/tools/experiment_tools.py), [`backend/app/analytics/recommendations.py`](backend/app/analytics/recommendations.py) |
| **Event Tracking & Ingestion** | `Live-verified` | NovaShop instantiates `Flagsmith(..., enable_events=True)` to emit `track_exposure_event` + `track_event(event=...)` + `flush_events()` (`HTTP 202` to `events.api.flagsmith.com`) alongside telemetry batches to `/api/v1/events/ingest`. | [`demo-app/backend/app/flagsmith_service.py`](demo-app/backend/app/flagsmith_service.py), [`backend/app/api/v1/events.py`](backend/app/api/v1/events.py) |
| **Management API & Live State Verification** | `Live-verified` | Fernet-encrypted `FLAGSMITH_ORG_TOKEN` client + post-mutation `verify_live_state()` readback + drift checks (`409 PreconditionDriftError`). | [`backend/app/agents/approval_executor.py`](backend/app/agents/approval_executor.py) |
| **Fail-Closed Agent Governance** | `Live-verified` | `releaseguard_agent_enabled` (kill switch) + `category_b_requires_confirmation` (tighten-only); 8s cache for reads, `force_refresh=True` immediately before protected mutations (`503 AGENT_HALTED`). | [`backend/app/services/agent_governance.py`](backend/app/services/agent_governance.py) |
| **Lifecycle State Write-Back** | `Live-verified` | Idempotent `rg:*` project tags + delimited `--- ReleaseGuard ---` description block preserving human text. | [`backend/app/services/flagsmith_writeback.py`](backend/app/services/flagsmith_writeback.py) |
| **Flagsmith Audit Log & Polling Drift** | `Live-verified` (Free plan = 0 entries) | `/api/v1/audit-logs/flagsmith` distinguishes `FLAGSMITH_OBSERVED`, `RELEASEGUARD_RECORDED`, and `UNAVAILABLE_FROM_FLAGSMITH`. Free plan retains `0` native entries. | [`backend/app/services/flagsmith_audit.py`](backend/app/services/flagsmith_audit.py) |
| **Stage 0 Segment Pre-Rollout** | `Unit-tested only` | Optional `include_stage_0_segment` (`rg_internal_testers`) pre-stage before percentage rollout (`1% -> 100%`). | [`backend/app/services/progressive_delivery/rollout_service.py`](backend/app/services/progressive_delivery/rollout_service.py) |
| **Flagsmith CLI v2 (`v2.0.0`)** | `Live-verified` (Read-only) | Pinned `flagsmith` v2.0.0 Go binary in `backend/Dockerfile` + typed `FlagsmithCLIAdapter` (`--json`, `shell=False`, 15s timeout, 512 KB cap, secret scrubbing). Wired into `FlagsmithGateway` and `/api/v1/flagsmith/identities/explain` (`transport="cli"` -> `OBSERVED_CLI_V2`). | [`backend/app/integrations/flagsmith_cli.py`](backend/app/integrations/flagsmith_cli.py) |
| **Official Flagsmith MCP Server** | `Live-verified` (Discovery & Read) / `Unit-tested only` (Mutation) | Streamable HTTP (`https://mcp.flagsmith.com` or self-hosted) with `Api-Key` auth, `54` discovered tools, per-agent allowlists (`MCP_AGENT_ALLOWLISTS`), and `PolicyEngine` + `approval_verified` gates. | [`backend/app/integrations/flagsmith_mcp.py`](backend/app/integrations/flagsmith_mcp.py) |
| **Unified Gateway & Self-Hosted Mode** | `Live-verified` (Gateway) / `Optional` (Self-hosted) | `FlagsmithGateway` routes `rest` (default), `cli`, and `mcp` with idempotency deduplication. Self-hosted mode (`docker-compose.flagsmith-local.yml`) has verified `flagsmith-postgres` isolation; Flagsmith experiment parity is verified on Flagsmith Cloud only. | [`backend/app/integrations/flagsmith_gateway.py`](backend/app/integrations/flagsmith_gateway.py), [`docker-compose.flagsmith-local.yml`](docker-compose.flagsmith-local.yml) |

### Multi-Transport Architecture: REST, CLI v2, and Official MCP

ReleaseGuard AI uses a **Unified `FlagsmithGateway`** ([`backend/app/integrations/flagsmith_gateway.py`](backend/app/integrations/flagsmith_gateway.py)) so deterministic REST remains the default while Flagsmith CLI v2 and Official MCP are first-class, policy-governed transports:

- **REST Management + Edge API (`strategy="rest"`, default):** Deterministic baseline for flag sync, v1/v2 versioning, multivariate splits, segment overrides, experiments, and `verify_live_state()` readback.
- **Flagsmith CLI v2 (`strategy="cli"`):** Executes the pinned `/usr/local/bin/flagsmith` (`v2.0.0`) binary inside the `backend` container via `subprocess.run(..., shell=False)` with strict argument validation, timeouts, and secret redaction. Supports read-only listing/inspection (`handle_flagsmith_list_flags`) and identity evaluation (`POST /api/v1/flagsmith/identities/explain` with `"transport": "cli"` -> `OBSERVED_CLI_V2`). CLI mutations are explicitly blocked at the gateway.
- **Official Flagsmith MCP (`strategy="mcp"`):** Connects over Streamable HTTP (`https://mcp.flagsmith.com`) with `Api-Key` authentication, discovering `54` tools. Enforces per-agent allowlists (`pr_agent`, `flag_agent`, `experiment_agent`) and requires `PolicyEngine` + `approval_verified=True` for mutating calls such as `update_environment_feature_state` (available in `handle_flagsmith_toggle_flag` and `approval_executor` via `transport_strategy="mcp"`).
- **Live Observability:** `GET /api/v1/system/integrations/flagsmith/observability?probe_mcp=true` and the **Integrations Center** (`/integrations`) report live health across Management REST, CLI v2, Official MCP, deployment mode (`cloud` vs `self_hosted`), and recent `AuditLog` status.

---

## 6. AI Agents and Safety

ReleaseGuard AI runs inside `ReleaseGuardSupervisor` ([`backend/app/agents/supervisor.py`](backend/app/agents/supervisor.py)), a LangGraph `StateGraph` that separates **LLM reasoning** from **deterministic execution**:

- **Manual Function Calling Only (`AFC = Disabled`)**: Gemini (`google-genai`, default `gemini-3.5-flash-lite`) proposes tool calls; it never executes mutations directly.
- **Specialist Agents**:
  - `pr_agent` ([`pr_agent.py`](backend/app/agents/specialists/pr_agent.py)): Analyzes PR diffs with XML untrusted-input sandboxing, runs `PatchValidator` (`sha_ok`, `binary_ok`, syntax/AST checks), and opens **Draft PRs (`draft=True`)** only.
  - `flag_agent` ([`flag_agent.py`](backend/app/agents/specialists/flag_agent.py)): Provisions flags, runs Flag Health scans, and executes approved retirements.
  - `experiment_agent` ([`experiment_agent.py`](backend/app/agents/specialists/experiment_agent.py)): Evaluates Bayesian posteriors, guardrails, and winner promotion requests.
- **Pydantic v2 + `PolicyEngine` Gate** ([`policy_engine.py`](backend/app/services/policy_engine.py)):
  - **Fail-Closed Flagsmith Agent Governance**: `releaseguard_agent_enabled` can halt all mutating Category B/C actions (`503 AGENT_HALTED`), and `category_b_requires_confirmation` can tighten confirmation. **Flagsmith can halt or tighten the agent but can never loosen the policy engine** (`Category C`, `FORBIDDEN`, non-self-approval, and drift checks cannot be disabled by any flag).
  - `FORBIDDEN`: `github.merge_pr`, `github.force_push`, `github.push_main` — permanently blocked (`403`).
  - `Category A`: Read/analyze operations — auto-executed and audited.
  - `Category B`: Non-production updates & Draft PRs (`draft=True`).
  - `Category C`: Production toggles, rollouts, rollbacks, flag archival/deletion, and `promote_experiment_winner` — **always** require human approval.
- **Non-Self-Approval, Drift Checks & Live Readback** ([`approval_executor.py`](backend/app/agents/approval_executor.py)): Enforces `requested_by_id != decided_by_id`, `SHA-256` `action_hash`, single-use execution (`409` on replay), `expected_precondition` drift detection, and `verify_live_state()` readback.

---

## 7. Bayesian Decision Engine

[`backend/app/analytics/bayesian.py`](backend/app/analytics/bayesian.py) implements a **pure-Python Beta-Binomial engine** (`math`, `random.Random`, zero LLM involvement):

- **Conjugate Posteriors & Monte Carlo**: Models Control and Treatment with $\text{Beta}(1 + k, 1 + (n - k))$ over `50,000` draws (`BAYESIAN_MC_SAMPLES=50000`) to compute `prob_treatment_beats_control`, 95% credible intervals, and expected loss.
- **Minimum Sample Adequacy Gate (`min_exposures = 100`)**: Enforced on **unique deduplicated participants per arm**. Below `100`, returns `INSUFFICIENT_DATA` and blocks promotion (`409 EXPERIMENT_NOT_READY`).
- **Guardrail Enforcement**: Evaluates `payment_failed` and `checkout_abandoned` against `guardrail_max_error_rate` (`0.05`), `soft_error_delta` (`0.015`), and `hard_error_delta` (`0.030`). Breaches return `GUARDRAIL_BREACHED` and block promotion (`409 GUARDRAIL_BREACHED`).
- **Expected Loss Threshold**: Promotion requires `expected_loss_choose_treatment < 0.005`.
- **Known Limitation (Two-Arm Scope)**: `BayesianCountsInput` compares **one Control arm vs. one Treatment arm**. The main demo uses 2-arm Flagsmith experiment **`#506` (`new_payment_flow`: `control` vs `express_token_v2`, metric `payment_completed`)**. 3-variant Flagsmith flags like **`#503` (`checkout_experience_v2`: `control` / `one_page_checkout` / `simplified_checkout`)** are labeled as 3-arm and kept outside the main demo path (unmapped third-arm events go to `unattributed_events`).
- **Known Limitation (Flagsmith Native Refresh Cooldown & `is_final`)**: Flagsmith's `POST /results/refresh/` enforces a ~180s cooldown (`429`), and `is_final` remains `false` while an experiment is `running` even when `variants` and `inference` are populated. See [`docs/flagsmith/native-results-investigation.md`](docs/flagsmith/native-results-investigation.md).
- **Known Limitation (Free-Plan Audit Logs & Change Requests)**: Flagsmith Free plans (`subscription.plan == "free"`) retain `0` audit log entries on `/api/v1/audit/` and do not support Feature Change Requests (Scale-Up/Enterprise only; see [`docs/flagsmith/change-requests-feasibility.md`](docs/flagsmith/change-requests-feasibility.md)). ReleaseGuard enforces its own four-eyes (`requested_by_id != decided_by_id`) Category C approval workflow and uses scheduled audit-log polling (not public webhooks) for out-of-band drift detection.

---

## 8. Feature-Flag Cleanup

Once an experiment winner is promoted or a rollout reaches `100%`, ReleaseGuard AI prevents stale-flag debt via `FlagLifecycleStatus` (`0014_flag_lifecycle`):

```text
PROPOSED -> CREATED -> ACTIVE -> EXPERIMENTING -> PROMOTED -> CLEANUP_RECOMMENDED -> CLEANUP_PR_CREATED -> CLEANUP_APPROVED -> CLEANED_UP
```

1. **Dependency Blocker**: `transition_flag_post_promotion()` blocks `CLEANUP_RECOMMENDED` if partial rollouts (`<100%`) or active experiments remain in any environment.
2. **Real AST/TSX Cleanup Draft PR (`POST /api/v1/flag-health/{flag_id}/cleanup-pr`)**: Fetches matching Python/TS/TSX files from GitHub, removes the flag wrapper while preserving the winning branch, validates via `PatchValidator`, and opens a GitHub **Draft PR (`draft=True`)**.
3. **Pre-Retirement Gate (`POST /api/v1/flag-health/{flag_id}/request-delete`)**: Blocks retirement with `409 CLEANUP_PRECONDITION_UNMET` while `code_references` remain. Once clear, queues a `Category C` approval that archives the flag in Flagsmith and marks it `CLEANED_UP`.

---

## 9. Architecture

```mermaid
flowchart LR
    OP["Release Engineer"] --> FE["Control Plane UI — Next.js 16 (:3000)"]
    FE <-->|"REST + SSE"| BE["Control Plane API — FastAPI (:8000)"]
    BE <--> AI["LangGraph Supervisor (Gemini AFC Disabled)"]
    BE <--> ENG["PolicyEngine, Bayesian, Risk, Cleanup"]
    BE <--> DB["PostgreSQL 16 (:5432) — Alembic 0001–0015"]

    SH["NovaShop Shopper / Simulator"] --> DF["NovaShop UI — Next.js 16 (:3001)"]
    DF --> DBK["NovaShop API — FastAPI (:8001)"]
    DF <-->|"Flagsmith JS SDK"| FS["Flagsmith Cloud #56055"]
    DBK <-->|"Edge SDK + track_event"| FS
    DBK -->|"POST /api/v1/events/ingest"| BE

    ENG <-->|"FlagsmithGateway: REST / CLI v2 / MCP"| FS
    ENG <-->|"Draft PRs & Checks"| GH["GitHub REST & Git Data API"]
```

- **Deep Engineering Reference:** See [`readme_refer.md`](readme_refer.md) for a repository-wide technical reference covering database schemas, Alembic migrations (`0001`–`0015`), API routes, agent state graphs, and security invariants.

---

## 10. Quick Start

### What You Need and Where to Get It
- **Docker & Docker Compose** (Docker Desktop running) — required to boot the 5-service stack (`postgres`, `backend`, `frontend`, `demo-backend`, `demo-frontend`).
- **Mandatory Core Env Vars** (from `.env.example`): `SECRET_KEY`, `AUTH_OPERATOR_PASSWORD`, `EVENT_INGEST_KEY` (required for startup/auth; `ENCRYPTION_KEY` recommended in production).
- **Optional External Credentials** (required only for live external integrations; the demo video and [`docs/phase1-live-proof-report.md`](docs/phase1-live-proof-report.md) provide evaluation evidence without requiring judges to provision keys):
  - `GEMINI_API_KEY` (Google AI Studio) — AI PR & release reasoning
  - `FLAGSMITH_ORG_TOKEN`, `FLAGSMITH_PROJECT_ID`, `FLAGSMITH_DEV_ENV_KEY` (Flagsmith Cloud / self-hosted) — live flags, Edge evaluation, MCP, CLI, and experiments
  - `GITHUB_PAT` or GitHub OAuth App (`GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`) — live PR sync & Draft PRs (note: the GitHub remote URL uses `Pravin98651/ReleaseGaurd-AI`)

### Start All 5 Services

```bash
cp .env.example .env
docker compose up -d --build
```

| Service | Container | Host Port | Purpose |
| :--- | :--- | :---: | :--- |
| **`frontend`** | `releaseguardai-frontend-1` | `3000` | ReleaseGuard AI Control Plane UI (`http://localhost:3000`) |
| **`backend`** | `releaseguardai-backend-1` | `8000` | FastAPI API, LangGraph Supervisor, PolicyEngine (`http://localhost:8000/docs`) |
| **`demo-frontend`** | `releaseguardai-demo-frontend-1` | `3001` | NovaShop Storefront UI (`http://localhost:3001`) |
| **`demo-backend`** | `releaseguardai-demo-backend-1` | `8001` | NovaShop API + Flagsmith Python SDK (`http://localhost:8001/api/health`) |
| **`postgres`** | `releaseguardai-postgres-1` | `5432` | PostgreSQL 16 (`0001`–`0015` Alembic migrations) |

### Optional: Self-Hosted Flagsmith Stack

To test against an isolated local Flagsmith instance instead of Flagsmith Cloud, start [`docker-compose.flagsmith-local.yml`](docker-compose.flagsmith-local.yml) and switch `FLAGSMITH_DEPLOYMENT_MODE=self_hosted` with `FLAGSMITH_SELF_HOSTED_*` variables in `.env`:

```bash
docker compose -f docker-compose.flagsmith-local.yml up -d
# Self-hosted Flagsmith UI & API available at http://localhost:8200
```

### Running Tests Locally

**Windows (PowerShell):**
```powershell
backend\.venv\Scripts\pytest.exe -q backend\tests
$env:PYTHONPATH = "demo-app/backend"; backend\.venv\Scripts\pytest.exe -q demo-app\tests
cd frontend; npx tsc --noEmit; npm run lint; npx vitest run
```

**Linux / macOS:**
```bash
backend/.venv/bin/pytest -q backend/tests
PYTHONPATH=demo-app/backend backend/.venv/bin/pytest -q demo-app/tests
cd frontend && npx tsc --noEmit && npm run lint && npx vitest run
```

---

## 11. Verification and Evidence

### Live vs. Synthetic vs. Deterministic Distinction

| Component | Provenance | Details |
|---|---|---|
| **GitHub PRs, Check Runs, Draft PRs** | **LIVE / VERIFIED** | Real API calls to `Pravin98651/ReleaseGaurd-AI` (zero auto-merges, `OPEN_GITHUB_PRS: 0` after teardown). |
| **Flagsmith Flags, Splits & Edge Evaluation** | **LIVE / VERIFIED** | Real Management v2 + Edge API calls against Project `#56055` (`Development #120019`; `Production #120020` untouched). |
| **NovaShop Shoppers & Event Cohorts** | **SIMULATED** | Deterministic synthetic cohorts (`synthetic_test_traffic: True`) routed through NovaShop + `/api/v1/events/ingest`. |
| **Bayesian Posteriors, Risk & Health Scores** | **VERIFIED (Deterministic)** | Pure-Python math executed on ingested PostgreSQL cohorts and repo ASTs. |
| **Manual Benchmark Baselines** | **ESTIMATED** | Manual engineering comparison times clearly tagged `ESTIMATED` alongside `VERIFIED_MEASURED` automated runs. |

### Proof Reports & Automated Test Suites

- **Phase 1 Live Proof Report (3 Repeatable Runs + Cohort Reconciliation):** [`docs/phase1-live-proof-report.md`](docs/phase1-live-proof-report.md)
- **Phase 2 Cleanup Lifecycle Proof Report (Real Draft PR `#17` + Gate):** [`docs/phase2-cleanup-proof-report.md`](docs/phase2-cleanup-proof-report.md)
- **Final Repository Audit & Readiness Report:** [`docs/HACKATHON_FINAL_AUDIT.md`](docs/HACKATHON_FINAL_AUDIT.md) · [`docs/HACKATHON_FINAL_READINESS_REPORT.md`](docs/HACKATHON_FINAL_READINESS_REPORT.md)
- **Known Limitations & Verification:** [`docs/verification-and-limitations.md`](docs/verification-and-limitations.md)
- **Screenshots:** [`docs/screenshots/`](docs/screenshots/) (`01-dashboard.png` through `07-novashop-demo.png`)

| Suite | Command | Observed Result |
|---|---|---|
| **Backend (`pytest`)** | `backend\.venv\Scripts\pytest.exe -q backend\tests` | **`199 passed`**, `0 failed` |
| **Demo App (`pytest`)** | `PYTHONPATH=demo-app/backend backend\.venv\Scripts\pytest.exe -q demo-app/tests` | **`16 passed`**, `0 failed` |
| **Frontend (`tsc`, `eslint`, `vitest`)** | `cd frontend && npx tsc --noEmit && npm run lint && npx vitest run` | **`13 files / 36 tests passed`**, `tsc` & `eslint` exit `0` |

---

## 12. Core vs. Extended Map

### Core Demo Path (6 Screens)
1. **Dashboard (`/dashboard`)** — Natural-language release objective & `ReleaseGuardSupervisor` launch.
2. **GitHub PR Analysis (`/pull-requests`)** — 7-dim risk scoring, `PatchValidator`, Draft PRs (`draft=True`).
3. **Flagsmith Hub & NovaShop (`/flagsmith`, `:3001`)** — Live Project `#56055` flags, segments, Identity Explainer, SDK evaluation.
4. **Experiments (`/experiments`)** — `#506` (`new_payment_flow`) Beta-Binomial + Flagsmith Native `/results/` reconciliation.
5. **Approvals (`/approvals`)** — Category C human approval (`requested_by_id != decided_by_id`), drift checks, `SHA-256` single-use.
6. **Progressive Delivery & Cleanup (`/progressive-delivery`, `/flag-health`)** — Canary stages, `verify_live_state()`, AST/TSX Cleanup Draft PRs.

### Extended Platform Capabilities (Beyond Core Demo)

- **Multi-Repo Organization Intelligence (`/organization`)**: Directed dependency graphs and cross-repo blast radius assessment.
- **DORA & Productivity Benchmarking (`/metrics`, `backend/scripts/run_benchmark.py`)**: `VERIFIED_MEASURED` automated timings alongside `ESTIMATED` manual baselines.
- **Persistent Automation Scheduling (`/schedules`)**: Cron-based background Flag Health & experiment checks.
- **Notifications & Shareable Readiness Reports (`/integrations`, `/shared/[token]`)**: Slack/Discord alerts, GitHub Check Runs, and revocable read-only release reports.
- **Flag Health Scanner (`/flag-health`)**: Repo-wide AST/TSX stale-flag detection without truncation false positives.

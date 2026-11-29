<div align="center">

# ReleaseGuard AI

**Autonomous AI Release Governance Control Plane — From Pull Request to Safe Production Release**

[![Python 3.14](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Flagsmith](https://img.shields.io/badge/Flagsmith-API_%7C_CLI_%7C_MCP-6633FF)](https://www.flagsmith.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-StateGraph_Supervisor-1C3C3C)](https://www.langchain.com/langgraph)
[![CI](https://img.shields.io/badge/CI-GitHub_Actions-2088FF?logo=githubactions&logoColor=white)](.github/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

ReleaseGuard AI closes the gap between **GitHub Pull Requests**, **Flagsmith Feature Flags & Experiments**, **Deterministic Bayesian Decisioning**, **Human-in-the-Loop Policy Governance**, **Progressive Delivery**, and **Automated Flag Cleanup**.

> **WeMakeDevs Toggle Wars Hackathon — Track 02 (AI Agents & Feature Flags) & Track 01 (Experimentation)**  
> **[Watch the 3-Minute Demo Video on YouTube](https://youtu.be/OXc6MeIbPxc)** · **[Integration Verification Matrix](docs/INTEGRATION_VERIFICATION_MATRIX.md)** · **[Engineering Walkthrough](docs/CODE_WALKTHROUGH.md)**

[Demo Video](#2-demo-video) · [How It Works](#6-end-to-end-workflow) · [Architecture](#7-architecture) · [Quick Start](#10-installation-and-local-development) · [Safety Model](#13-safety-and-human-approval)

</div>

![ReleaseGuard AI Flagsmith Hub](docs/screenshots/06-flagsmith-hub.png)

---

## Table of Contents

- [1. Project Overview](#1-project-overview)
- [2. Demo Video](#2-demo-video)
- [3. Problem Statement](#3-problem-statement)
- [4. Our Solution](#4-our-solution)
- [5. Key Features](#5-key-features)
- [6. End-to-End Workflow](#6-end-to-end-workflow)
- [7. Architecture](#7-architecture)
- [8. Technology Stack](#8-technology-stack)
- [9. Screenshots and Product Walkthrough](#9-screenshots-and-product-walkthrough)
- [10. Installation and Local Development](#10-installation-and-local-development)
- [11. Environment Variables](#11-environment-variables)
- [12. API Documentation](#12-api-documentation)
- [13. Safety and Human Approval](#13-safety-and-human-approval)
- [14. Testing and Quality Assurance](#14-testing-and-quality-assurance)
- [15. Project Structure](#15-project-structure)
- [16. Limitations and Future Improvements](#16-limitations-and-future-improvements)
- [17. Hackathon Information](#17-hackathon-information)
- [18. License and Credits](#18-license-and-credits)

---

## 1. Project Overview

**ReleaseGuard AI** separates **AI reasoning** from **production execution**. Gemini proposes structured actions inside a LangGraph `StateGraph` with Automatic Function Calling disabled (`AFC = Disabled`), deterministic Python computes 7-dimension PR risk scores and Beta-Binomial experiment posteriors, `PolicyEngine` enforces strict authorization boundaries, and **Flagsmith** acts as both the feature-flag/experiment system of record and the **fail-closed kill switch** (`releaseguard_agent_enabled`) that governs the AI agent itself.

*(Note on repository URL: the remote GitHub repository is hosted at [`Pravin98651/ReleaseGaurd-AI`](https://github.com/Pravin98651/ReleaseGaurd-AI), while the product and codebase branding is **ReleaseGuard AI**.)*

---

## 2. Demo Video

- **YouTube Walkthrough (3 Minutes):** **[https://youtu.be/OXc6MeIbPxc](https://youtu.be/OXc6MeIbPxc)**
- **Recording Script & Checklist:** [`docs/HACKATHON_VIDEO_SCRIPT.md`](docs/HACKATHON_VIDEO_SCRIPT.md)

The video walks through the complete workflow on **Flagsmith Cloud Project `#56055` (`Development #120019`)** and **GitHub (`Pravin98651/ReleaseGaurd-AI`)**: PR risk analysis → Flagsmith flag & Experiment `#506` (`new_payment_flow`) with Bayesian guardrails → independent reviewer Category C approval → live Flagsmith `releaseguard_agent_enabled` kill switch (`503 AGENT_HALTED`) → live Management + Edge readback verification and AST/TSX flag cleanup.

---

## 3. Problem Statement

Modern software teams deploy continuously, yet production releases fail at the seams between disconnected systems:

1. **Unprotected Code Changes:** High-risk checkout, payment, and API changes land on `main` without runtime feature-flag protection.
2. **Manual Flagsmith Wiring:** Wrapping code behind flags, preserving multivariate state IDs across environments, and creating segments is tedious and error-prone.
3. **Unsafe Experimentation:** Teams ship A/B tests without minimum participant sample gates or automated guardrail abort rules.
4. **Risky AI Automation:** Giving an LLM raw write credentials to production feature flags or GitHub merge buttons invites hallucinated outages.
5. **Indefinite Stale-Flag Debt:** After an experiment finishes, dead flag branches accumulate across Python and TypeScript files indefinitely.

---

## 4. Our Solution

ReleaseGuard AI unifies all stages in a single **fail-closed control plane**:

- **AI Reasons, Never Mutates:** `ReleaseGuardSupervisor` (`backend/app/agents/supervisor.py`) coordinates specialist agents (`pr_agent`, `flag_agent`, `experiment_agent`) with `AFC = Disabled`. Every tool proposal is validated by Pydantic v2 and `PolicyEngine` before touching external APIs.
- **Flagsmith at the Core (`FlagsmithGateway`):** Unifies **Management & Edge REST APIs** (default), **Flagsmith CLI v2 (`v2.0.0`)** (read-only inspection & identity evaluation), and the **Official Flagsmith MCP Server** (`54` tools under per-agent allowlists and `PolicyEngine` approval gates).
- **Deterministic Math for Release Decisions:** Pure-Python Beta-Binomial statistics (`50,000` Monte Carlo draws, zero LLM math) enforce sample-size (`min_exposures = 100`) and error-rate guardrails, reconciled against Flagsmith native `/results/`.
- **Human Sign-Off & Kill Switch:** Production changes, rollouts, deletions, and experiment winner promotions require single-use `SHA-256` hash-bound approval from an independent reviewer (`requested_by_id != decided_by_id`), plus a live re-check of Flagsmith's `releaseguard_agent_enabled` flag immediately before execution.

---

## 5. Key Features

Every Flagsmith & platform capability below carries its honest verification status (see [`docs/INTEGRATION_VERIFICATION_MATRIX.md`](docs/INTEGRATION_VERIFICATION_MATRIX.md) for full details):

| Capability | Verification Status | What It Does & How It Works | Source |
|---|---|---|---|
| **Flagsmith REST (Mgmt v1/v2 + Edge)** | `Live-verified` | Default transport for flag catalog sync, v2 feature versioning (`use_v2_feature_versioning`), multivariate splits, and `verify_live_state()` readback. | [`flagsmith_client.py`](backend/app/integrations/flagsmith_client.py) |
| **Flagsmith CLI v2 (`v2.0.0`)** | `Live-verified` *(Read-only)* | Pinned `flagsmith` v2.0.0 Go binary in `backend/Dockerfile` (`shell=False`, timeout, secret scrubbing); powers gateway flag listing & `/api/v1/flagsmith/identities/explain` (`transport="cli"` → `OBSERVED_CLI_V2`). CLI mutations are blocked. | [`flagsmith_cli.py`](backend/app/integrations/flagsmith_cli.py) |
| **Official Flagsmith MCP Server** | `Live-verified` *(Discovery & Read)* / `Unit-tested only` *(Mutation)* | Streamable HTTP (`https://mcp.flagsmith.com`) discovering `54` tools with per-agent allowlists (`pr_agent` read-only), JSON Schema validation, and mandatory `PolicyEngine` + `approval_verified` gates. | [`flagsmith_mcp.py`](backend/app/integrations/flagsmith_mcp.py) |
| **Unified `FlagsmithGateway`** | `Live-verified` | Routes `rest` (default), `cli`, and `mcp` with idempotency deduplication, standardized metadata, and mandatory REST readback. | [`flagsmith_gateway.py`](backend/app/integrations/flagsmith_gateway.py) |
| **Fail-Closed Agent Governance** | `Live-verified` | Evaluates `releaseguard_agent_enabled` (kill switch) and `category_b_requires_confirmation` (tighten-only); protected mutations force-refresh governance (`force_refresh=True`) and block (`503 AGENT_HALTED`) if off or unreachable. | [`agent_governance.py`](backend/app/services/agent_governance.py) |
| **Experimentation & Bayesian Engine** | `Live-verified` | Pure-Python Beta-Binomial engine + error guardrails reconciled against Flagsmith native `/results/` (`#506` `new_payment_flow` with NovaShop SDK `enable_events=True`). | [`bayesian.py`](backend/app/analytics/bayesian.py), [`recommendations.py`](backend/app/analytics/recommendations.py) |
| **AI PR Intelligence & Draft PRs** | `Live-verified` | 7-dimension PR risk scoring, XML untrusted-input sandboxing, `PatchValidator` AST/TSX checks, and Draft PRs only (`draft=True`). | [`pr_agent.py`](backend/app/agents/specialists/pr_agent.py), [`patch_validator.py`](backend/app/services/patch_validator.py) |
| **Category C Approvals & Drift Gate** | `Live-verified` | Four-eyes non-self-approval (`requested_by_id != decided_by_id`), single-use `SHA-256` `action_hash` (`409` replay block), and precondition drift checks (`409`). | [`approval_executor.py`](backend/app/agents/approval_executor.py) |
| **Lifecycle Metadata Write-Back** | `Live-verified` | Writes idempotent `rg:*` tags and delimited `--- ReleaseGuard ---` description blocks back to Flagsmith while preserving human text. | [`flagsmith_writeback.py`](backend/app/services/flagsmith_writeback.py) |
| **AST/TSX Flag Cleanup & Gate** | `Live-verified` | Scans repos without truncation false positives, generates validated Cleanup Draft PRs, and blocks flag archival (`409 CLEANUP_PRECONDITION_UNMET`) while references exist. | [`flag_health.py`](backend/app/analytics/flag_health.py), [`flags.py`](backend/app/api/v1/flags.py) |
| **Self-Hosted Flagsmith Compose** | `Optional` *(Startup-tested)* | Isolated `flagsmith-postgres` + `flagsmith/flagsmith:latest` stack on port `:8200`; self-hosted experiment parity is unverified live (experiments live-verified on Cloud only). | [`docker-compose.flagsmith-local.yml`](docker-compose.flagsmith-local.yml) |

*(Additional extended capabilities beyond the 6-screen demo path include multi-repo organization dependency graphs, cron-based automation schedules, Slack/Discord notifications, GitHub Check Runs, shareable readiness reports, and DORA/benchmark tracking.)*

---

## 6. End-to-End Workflow

```mermaid
flowchart LR
    REPO["1. Connect GitHub Repo & Sync PR"] --> AI["2. LangGraph Supervisor + Gemini (AFC Disabled)"]
    AI --> RISK["3. 7-Dim PR Risk + Flagsmith Opportunity"]
    RISK --> PATCH["4. PatchValidator + Draft PR (draft=True)"]
    PATCH --> FS["5. Flagsmith Flag & Segment Setup"]
    FS --> EXP["6. Experiment #506 (NovaShop + Native /results/)"]
    EXP --> BAYES["7. Beta-Binomial + Guardrail Gates"]
    BAYES --> KILL{"8. Flagsmith Kill Switch Active?"}
    KILL -->|"OFF / Unreachable"| HALT["503 AGENT_HALTED (Fail-Closed)"]
    KILL -->|"ON"| APP["9. Category C Reviewer Approval (Non-Self)"]
    APP --> EXEC["10. Execute + verify_live_state() + Audit + Cleanup Draft PR"]
```

---

## 7. Architecture

```mermaid
flowchart TB
    OP["Release Engineer / Reviewer"] --> FE["Control Plane UI — Next.js 16 (:3000)"]
    FE <-->|"REST + SSE + Auth Cookie"| BE["Control Plane API — FastAPI (:8000)"]

    subgraph ORCH["AI & Policy Governance Layer"]
        SUP["ReleaseGuardSupervisor (LangGraph)"] -->|"AFC Disabled"| GEM["Gemini (gemini-3.5-flash-lite)"]
        SUP -->|"Pydantic Validated Proposals"| POL["PolicyEngine (A / B / C / FORBIDDEN)"]
        POL --> APPEXEC["ApprovalExecutor (SHA-256 + Drift Check)"]
        BAY["Pure-Python Bayesian & Risk Engines"]
    end

    BE <--> ORCH
    BE <--> DB["PostgreSQL 16 (:5432) — Alembic 0001–0016"]
    BE <--> SCHED["SchedulerService (DB Leases) + Notification & SSE Bus"]

    subgraph GW["Unified FlagsmithGateway"]
        REST["REST Client (Mgmt v1/v2 + Edge)"]
        CLI["Flagsmith CLI v2 (v2.0.0 Read-Only)"]
        MCP["Official MCP (https://mcp.flagsmith.com)"]
    end

    ORCH <--> GW
    GW <--> FS["Flagsmith Cloud #56055 (or Self-Hosted :8200)"]
    ORCH <-->|"Draft PRs & Check Runs"| GH["GitHub REST & Git Data API"]

    SH["NovaShop Shopper / Simulator"] --> DFE["NovaShop UI — Next.js 16 (:3001)"]
    DFE --> DBE["NovaShop API — FastAPI (:8001)"]
    DFE <-->|"Flagsmith JS SDK"| FS
    DBE <-->|"Python SDK (enable_events=True)"| FS
    DBE -->|"POST /api/v1/events/ingest"| BE
```

---

## 8. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | Next.js 16 (`App Router`, Turbopack), React 19, TypeScript 5, Tailwind CSS 4, Recharts, Lucide Icons |
| **Backend** | Python 3.14, FastAPI, Pydantic v2, Pydantic Settings, SQLAlchemy 2 (async), Alembic (`0001`–`0016`), `httpx`, `cryptography` (Fernet) |
| **AI & Orchestration** | LangGraph (`StateGraph`), Google Gemini (`google-genai`, `AFC = Disabled`), deterministic Python math (`math`, `random.Random`) |
| **Integrations** | Flagsmith Management v1/v2 + Edge + Events API, Flagsmith CLI `v2.0.0`, Official Flagsmith MCP Server (`https://mcp.flagsmith.com`), GitHub REST & Git Data API |
| **Database** | PostgreSQL 16 (primary runtime), SQLite (`aiosqlite`, local/CI test fallback) |
| **Infrastructure & CI** | Docker, Docker Compose (5-service app stack + optional self-hosted Flagsmith Compose), GitHub Actions CI |
| **Testing & Lint** | `pytest`, `pytest-asyncio`, `ruff`, Vitest, React Testing Library, ESLint 9, TypeScript `tsc` |

---

## 9. Screenshots and Product Walkthrough

> All screenshots below are captured from live application views running against **Flagsmith Cloud Project `#56055`** (with synthetic NovaShop traffic explicitly labeled).

### Flagsmith Hub (`Project #56055`, Environments & Catalog)
![Flagsmith Hub](docs/screenshots/06-flagsmith-hub.png)

### Experiments & Bayesian Analytics (Native + Local Reconciliation)
![Experiments & Bayesian Analytics](docs/screenshots/04-experiments.png)

### Approval Center (Category C Single-Use & Precondition Revalidation)
![Approval Center](docs/screenshots/05-approvals.png)

### Releases & Gradual Rollout Tracker
![Releases Workspace](docs/screenshots/03-releases-workspace.png)

### NovaShop Checkout Storefront (`:3001` Flagsmith SDK + Simulator)
![NovaShop Demo](docs/screenshots/07-novashop-demo.png)

---

## 10. Installation and Local Development

### Prerequisites ("What You Need and Where to Get It")

- **Docker & Docker Compose** (Docker Desktop running) — required to boot all 5 services cleanly.
- **Core Environment Variables** (mandatory for startup/auth; defined in [`.env.example`](.env.example)):
  - `SECRET_KEY`, `AUTH_OPERATOR_PASSWORD`, `EVENT_INGEST_KEY` (and `ENCRYPTION_KEY` required when `APP_ENV=production`).
- **External Integration Credentials** *(optional — required only for live GitHub, Gemini, and Flagsmith calls; judges can evaluate via the [YouTube Demo](https://youtu.be/OXc6MeIbPxc) and [`docs/phase1-live-proof-report.md`](docs/phase1-live-proof-report.md) without configuring external keys; operators can also enter Flagsmith credentials directly in the Login Portal UI)*:
  - `GEMINI_API_KEY` ([Google AI Studio](https://aistudio.google.com/)) — AI PR & release reasoning
  - `FLAGSMITH_ORG_TOKEN`, `FLAGSMITH_PROJECT_ID`, `FLAGSMITH_DEV_ENV_KEY` ([Flagsmith](https://app.flagsmith.com/)) — live flags, Edge evaluation, MCP, CLI, experiments
  - `GITHUB_PAT` or GitHub OAuth App (`GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`) — live PR sync & Draft PR creation

### Option A: Start Full 5-Service Stack with Docker Compose

```bash
git clone https://github.com/Pravin98651/ReleaseGaurd-AI.git
cd ReleaseGaurd-AI
cp .env.example .env
# Edit .env to set AUTH_OPERATOR_PASSWORD (and optional GEMINI/FLAGSMITH/GITHUB tokens)
docker compose up -d --build
```

| Service | Container | Host Port | URL / Purpose |
|---|---|---|---|
| **`frontend`** | `releaseguardai-frontend-1` | `3000` | Landing page (`http://localhost:3000/`) & Control Plane UI (`/dashboard`) |
| **`backend`** | `releaseguardai-backend-1` | `8000` | FastAPI API, LangGraph Supervisor, PolicyEngine (`http://localhost:8000/docs`) |
| **`demo-frontend`** | `releaseguardai-demo-frontend-1` | `3001` | NovaShop Storefront UI (`http://localhost:3001`) |
| **`demo-backend`** | `releaseguardai-demo-backend-1` | `8001` | NovaShop API + Flagsmith Python SDK (`http://localhost:8001/api/health`) |
| **`postgres`** | `releaseguardai-postgres-1` | `5432` | PostgreSQL 16 (runs Alembic migrations `0001`–`0015` automatically on backend start) |

### Option B: Local Non-Docker Development Setup

**Backend (Windows PowerShell):**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:USE_SQLITE_FALLBACK = "true"
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

**Backend (Linux / macOS):**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export USE_SQLITE_FALLBACK=true
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

**Frontend (Windows / Linux / macOS):**
```bash
cd frontend
npm ci
npm run dev
```

### Option C: Optional Self-Hosted Flagsmith Stack

```bash
docker compose -f docker-compose.flagsmith-local.yml up -d
# Self-hosted Flagsmith UI & API available at http://localhost:8200 (allow ~90s for initial Django migrations)
```

---

## 11. Environment Variables

All environment variables are declared in [`backend/app/core/config.py`](backend/app/core/config.py) and templated in [`.env.example`](.env.example):

| Variable Group | Key Variables | Required | Example Placeholder |
|---|---|---|---|
| **Core Runtime & Crypto** | `APP_ENV`, `SECRET_KEY`, `ENCRYPTION_KEY`, `CORS_ORIGINS` | **Yes** (`ENCRYPTION_KEY` req. in prod) | `development`, `change-me-32-char-random-string` |
| **Database** | `POSTGRES_*`, `DATABASE_URL`, `USE_SQLITE_FALLBACK`, `AUTO_CREATE_TABLES` | **Yes** | `postgresql+asyncpg://releaseguard:releaseguard@postgres:5432/releaseguard` |
| **Authentication & RBAC** | `REQUIRE_AUTH`, `AUTH_SESSION_TTL_SECONDS`, `AUTH_OPERATOR_EMAIL`, `AUTH_OPERATOR_PASSWORD` | **Yes** (password req. when auth enabled) | `true`, `operator@releaseguard.local` |
| **Gemini AI** | `GEMINI_API_KEY`, `GEMINI_MODEL` | Optional *(live AI)* | `gemini-3.5-flash-lite` |
| **GitHub** | `GITHUB_PAT`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `GITHUB_OAUTH_REDIRECT_URI`, `GITHUB_WEBHOOK_SECRET` | Optional *(live GitHub)* | `http://localhost:3000/settings?github_callback=1` |
| **Flagsmith Cloud** | `FLAGSMITH_DEPLOYMENT_MODE`, `FLAGSMITH_API_URL`, `FLAGSMITH_EDGE_API_URL`, `FLAGSMITH_ORG_TOKEN`, `FLAGSMITH_PROJECT_ID`, `FLAGSMITH_DEV_ENV_KEY`, `FLAGSMITH_STAGING_ENV_KEY`, `FLAGSMITH_PROD_ENV_KEY` | Optional *(live Flagsmith)* | `cloud`, `https://api.flagsmith.com/api/v1` |
| **Flagsmith CLI v2 & MCP** | `FLAGSMITH_CLI_BIN`, `FLAGSMITH_CLI_TIMEOUT_SECONDS`, `FLAGSMITH_MCP_ENABLED`, `FLAGSMITH_MCP_URL`, `FLAGSMITH_MCP_TIMEOUT_SECONDS` | Optional | `flagsmith`, `https://mcp.flagsmith.com` |
| **Self-Hosted Overrides** | `FLAGSMITH_SELF_HOSTED_API_URL`, `FLAGSMITH_SELF_HOSTED_ORG_TOKEN`, `FLAGSMITH_SELF_HOSTED_PROJECT_ID`, `FLAGSMITH_SELF_HOSTED_*_ENV_KEY` | Optional | `http://localhost:8200/api/v1` |
| **Governance & Analytics** | `FLAGSMITH_GOVERNANCE_CACHE_TTL_SECONDS`, `CATEGORY_B_REQUIRES_CONFIRMATION`, `APPROVAL_TTL_SECONDS`, `BAYESIAN_MC_SAMPLES`, `BAYESIAN_MIN_EXPOSURES`, `EVENT_INGEST_KEY` | Defaults provided | `8`, `true`, `900`, `50000`, `100` |
| **Frontend & Demo App** | `NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_DEMO_APP_URL`, `NEXT_PUBLIC_FLAGSMITH_UI_BASE_URL`, `NEXT_PUBLIC_FLAGSMITH_ENV_KEY`, `FLAGSMITH_SERVER_ENV_KEY`, `RELEASEGUARD_API_URL`, `RELEASEGUARD_PUBLIC_API_URL`, `RELEASEGUARD_INGEST_KEY` | **Yes** (Compose defaults set) | `http://localhost:8000`, `http://localhost:3001` |

---

## 12. API Documentation

Interactive OpenAPI/Swagger documentation is served at `http://localhost:8000/docs`. Key endpoints (all prefixed with `/api/v1` unless noted):

| Domain | Method & Path | Purpose |
|---|---|---|
| **System & Health** | `GET /health` · `GET /api/v1/system/health` | Runtime health, DB status, and integration connectivity |
| **Governance & Observability** | `GET /api/v1/system/governance` · `GET /api/v1/system/integrations/flagsmith/observability` | Live Flagsmith kill switch state + REST/CLI/MCP observability (`?probe_mcp=true`) |
| **Auth & Settings** | `GET /api/v1/auth/status` · `POST /api/v1/auth/login` · `POST /api/v1/auth/logout` | Session RBAC check, password login (`HttpOnly` cookie + Bearer), sign-out |
| **Integrations** | `POST /api/v1/integrations/flagsmith` · `POST /api/v1/integrations/github/pat` | Verify & Fernet-encrypt Flagsmith or GitHub credentials into PostgreSQL |
| **Agent Orchestrator** | `POST /api/v1/agent/sessions/{session_id}/run` · `GET /api/v1/agent/tasks/{task_id}/stream` | Launch LangGraph supervisor task and stream live steps over SSE |
| **Repositories & PRs** | `POST /api/v1/repositories/{repo_id}/pull-requests/sync` · `POST /api/v1/pull-requests/{pr_id}/analyze` | Sync GitHub PRs, run 7-dim AI risk analysis, validate & open Draft PRs |
| **Flagsmith Hub & Flags** | `GET /api/v1/flagsmith/command-center` · `POST /api/v1/flagsmith/identities/explain` · `POST /api/v1/feature-flags/sync` | Command center state, Edge or CLI v2 (`transport="cli"`) explainer, flag sync |
| **Experiments & Events** | `POST /api/v1/events/ingest` · `GET /api/v1/experiments/{exp_id}/analysis` · `POST /api/v1/experiments/{exp_id}/promote-winner` | Telemetry ingest, Beta-Binomial posteriors (`409` guardrail/sample gates), Category C promotion request |
| **Approvals & Rollouts** | `GET /api/v1/approvals` · `POST /api/v1/approvals/{approval_id}/approve` · `POST /api/v1/rollouts/{rollout_id}/advance` | Single-use non-self-approval execution (`409` on replay/drift) and canary stages |
| **Flag Health & Audit** | `POST /api/v1/flag-health/{flag_id}/cleanup-pr` · `POST /api/v1/flag-health/{flag_id}/request-delete` · `GET /api/v1/audit-logs` | AST/TSX Cleanup Draft PRs, `409` pre-retirement gate, immutable & Flagsmith audit logs |

---

## 13. Safety and Human Approval

1. **Four-Tier `PolicyEngine` (`backend/app/services/policy_engine.py`):**
   - `Category A`: Read-only analysis & inspection (auto-executed, audited).
   - `Category B`: Non-production flag updates & GitHub Draft PRs (`draft=True`).
   - `Category C`: Production toggles, rollouts, rollbacks, flag deletion/archival, and `promote_experiment_winner` — **always** pause for human approval (`202 Accepted`).
   - `FORBIDDEN`: `github.merge_pr`, `github.force_push`, `github.push_main` — hard-blocked (`403`).
2. **Non-Self-Approval & Replay Defense (`backend/app/agents/approval_executor.py`):**
   - Enforces `requested_by_id != decided_by_id` at both API and executor layers.
   - Binds payloads with a `SHA-256` `action_hash`, enforces `APPROVAL_TTL_SECONDS` (`900s`), rejects replays (`409`), revalidates live Flagsmith state against `expected_precondition` (`409 PreconditionDriftError`), and verifies external state via `verify_live_state()`.
3. **Fail-Closed Flagsmith Kill Switch (`backend/app/services/agent_governance.py`):**
   - Reads `releaseguard_agent_enabled` and `category_b_requires_confirmation` from Flagsmith (`8s` cache for status polling; `force_refresh=True` immediately before every protected mutation).
   - If `releaseguard_agent_enabled` is off or Flagsmith is unreachable, mutating Category B/C actions halt with `503 AGENT_HALTED`. Flagsmith can only tighten (never loosen) `PolicyEngine`.
4. **CLI & MCP Sandboxing:**
   - `FlagsmithCLIAdapter` executes only allowlisted subcommands (`--version`, `api`, `evaluate`) via `subprocess.run(..., shell=False)` with timeouts, byte limits, and secret scrubbing.
   - `FlagsmithMCPManager` enforces per-agent tool allowlists (`MCP_AGENT_ALLOWLISTS`), JSON Schema validation, explicit `environment_name` checks, and `approval_verified=True` on mutating MCP tools.

```mermaid
sequenceDiagram
    autonumber
    participant AI as ReleaseGuardSupervisor
    participant POL as PolicyEngine
    participant GOV as Flagsmith Governance
    participant REV as Independent Reviewer
    participant GW as FlagsmithGateway

    AI->>POL: Propose Category C mutation + expected_precondition
    POL->>GOV: Force-refresh releaseguard_agent_enabled
    alt Kill switch OFF or Flagsmith unreachable
        GOV-->>POL: Halted (fail-closed)
        POL-->>AI: 503 AGENT_HALTED + AuditLog(BLOCKED)
    else Kill switch ON
        POL-->>REV: Queue single-use Approval (SHA-256 action_hash)
        REV->>POL: Approve (requested_by_id != decided_by_id)
        POL->>GW: Revalidate live Flagsmith state (409 on drift)
        POL->>GW: Execute mutation via REST/MCP + readback check
        GW-->>POL: Management + Edge state verified
        POL-->>AI: Resume LangGraph thread with verified result
    end
```

---

## 14. Testing and Quality Assurance

### Windows (PowerShell)
```powershell
backend\.venv\Scripts\ruff.exe check backend/app backend/tests backend/scripts demo-app
backend\.venv\Scripts\pytest.exe -q backend\tests
$env:PYTHONPATH = "demo-app/backend"; backend\.venv\Scripts\pytest.exe -q demo-app\tests
cd frontend; npx next typegen; npx tsc --noEmit; npm run lint; npx vitest run; npm run build
```

### Linux / macOS
```bash
ruff check backend/app backend/tests backend/scripts demo-app
backend/.venv/bin/pytest -q backend/tests
PYTHONPATH=demo-app/backend backend/.venv/bin/pytest -q demo-app/tests
cd frontend && npx next typegen && npx tsc --noEmit && npm run lint && npx vitest run && npm run build
```

### Observed Verification Results

| Check | Result | Reference |
|---|---|---|
| **Backend `pytest`** (`backend/tests`) | **`219 passed`**, `0 failed` | [`test_audit_regressions.py`](backend/tests/test_audit_regressions.py), [`test_governance_and_gateway_hardening.py`](backend/tests/test_governance_and_gateway_hardening.py) |
| **Backend & Demo Ruff** (`backend/app`, `tests`, `scripts`, `demo-app`) | **`All checks passed!`** (`0` errors) | [`.github/workflows/ci.yml`](.github/workflows/ci.yml) |
| **Demo App `pytest`** (`demo-app/tests`) | **`17 passed`**, `0 failed` | [`demo-app/tests/`](demo-app/tests/) |
| **Frontend `tsc`, `eslint`, `vitest`, `next build`** | **`14 files / 41 tests passed`**, `0` TS/ESLint errors, build exit `0` | [`frontend/__tests__/`](frontend/__tests__/) |
| **Clean SQLite Alembic Migration + Compose Config** | `alembic upgrade head` (`0016_unique_users_github_login`) + `docker compose config -q` pass | [`docker-compose.yml`](docker-compose.yml) |
| **Live Proof (`phase1_live_proof.py` on `#506`, Nov 27)** | **`exit 0` (`443.5s`)** Scenario C/B (`409`), Scenario A (`P=0.99934`), Cat C approval & live Edge readback (`100% express_token_v2`), dev `50/50` restored | [`docs/phase1-live-proof-report.md`](docs/phase1-live-proof-report.md), [`docs/phase1-live-proof-506.json`](docs/phase1-live-proof-506.json) |

---

## 15. Project Structure

```text
ReleaseGuard AI/
├── .github/
│   ├── workflows/ci.yml              # GitHub Actions CI (backend, demo-app, frontend)
│   └── PULL_REQUEST_TEMPLATE.md
├── backend/
│   ├── alembic/versions/             # PostgreSQL migrations (0001–0016)
│   ├── app/
│   │   ├── agents/                   # LangGraph supervisor, specialist agents, tools, approval_executor
│   │   ├── analytics/                # Pure-Python Bayesian engine, recommendations, flag health
│   │   ├── api/v1/                   # FastAPI REST & SSE routers + RBAC dependencies
│   │   ├── core/                     # Config (Settings), PostgreSQL/SQLite session, Fernet security
│   │   ├── integrations/             # Flagsmith REST, CLI v2, Official MCP, Gateway, GitHub client
│   │   ├── models/                   # SQLAlchemy 2 ORM models & enums
│   │   ├── schemas/                  # Pydantic v2 request/response contracts
│   │   └── services/                 # PolicyEngine, AgentGovernance, Flagsmith write-back/audit, PatchValidator, scheduler
│   ├── scripts/                      # Repeatable live proof & benchmark scripts
│   ├── tests/                        # 219 backend tests (policy, gateway, MCP, CLI, Bayesian, cleanup, regressions)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── app/                          # Public landing page (/) + Control Plane routes
│   ├── components/                   # AppShell, AuthGate, ApprovalActionCard, NotificationBell, EvidenceBadge
│   ├── hooks/                        # Control plane status & session polling hook
│   ├── lib/                          # Typed API client, SSE subscriber, Flagsmith deep links
│   └── __tests__/                    # 14 Vitest suites (41 tests)
├── demo-app/                         # NovaShop Flagsmith-gated checkout app (:3001 / :8001)
├── docs/                             # Engineering walkthrough, verification matrix, proof reports, screenshots
├── infrastructure/flagsmith/         # Self-hosted Flagsmith env template & notes
├── docker-compose.yml                # Main 5-service stack
├── docker-compose.flagsmith-local.yml# Optional isolated self-hosted Flagsmith stack (:8200)
├── .env.example
├── CONTRIBUTING.md
├── SECURITY.md
├── LICENSE
└── README.md
```

---

## 16. Limitations and Future Improvements

- **Flagsmith Free Plan Limits:** Native `/api/v1/audit/` retains `0` entries and Feature Change Requests require Scale-Up/Enterprise plans; UI labels `UNAVAILABLE_FROM_FLAGSMITH` vs `RELEASEGUARD_RECORDED` transparently.
- **Two-Arm Bayesian Scope:** `bayesian.py` compares one `control` arm vs. one `treatment` arm (main demo uses 2-arm Experiment `#506` `new_payment_flow`; 3-variant `#503` `checkout_experience_v2` routes unmapped third-arm events to `unattributed_events`).
- **Flagsmith Native `/results/refresh/` Cooldown:** Enforces a ~180s `429` cooldown, and `is_final` remains `false` while an experiment is `running` even when `variants` and `inference` populate ([investigation notes](docs/flagsmith/native-results-investigation.md)).
- **Self-Hosted Mode Parity:** [`docker-compose.flagsmith-local.yml`](docker-compose.flagsmith-local.yml) is startup-tested at the Compose/PostgreSQL level; full self-hosted flag and experiment parity is not live-verified (experiments live-verified on Flagsmith Cloud only).
- **Single-Worker In-Process Scheduler & Caches:** The DB-leased `SchedulerService` polling worker, the 8s governance cache, and gateway idempotency cache live in memory; multi-replica production deployments should run one dedicated scheduler worker or Redis-backed coordination and caches.

---

## 17. Hackathon Information

- **Event:** WeMakeDevs — **Toggle Wars: The Flagsmith Experimentation Hackathon**
- **Primary Track:** **Track 02 — AI Agents & Feature Flags** *(secondary fit: **Track 01 — Experimentation**)*
- **What Makes Flagsmith Essential:** Deleting Flagsmith breaks ReleaseGuard AI completely — Flagsmith is the system of record for catalog flags, v2 versions, Edge identity evaluation, native experiments (`#506`), Official MCP (`54` tools), CLI v2, lifecycle metadata write-back, and the fail-closed `releaseguard_agent_enabled` kill switch governing the AI agent itself.

---

## 18. License and Credits

- **License:** Released under the [MIT License](LICENSE).
- **Key Open-Source & Platform Credits:** [Flagsmith](https://www.flagsmith.com/), [FastAPI](https://fastapi.tiangolo.com/), [Next.js](https://nextjs.org/), [LangGraph](https://www.langchain.com/langgraph), [Google Gemini (`google-genai`)](https://ai.google.dev/), [SQLAlchemy](https://www.sqlalchemy.org/), and [PostgreSQL](https://www.postgresql.org/).

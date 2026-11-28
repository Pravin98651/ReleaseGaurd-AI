# ReleaseGuard AI — Integration Verification Matrix

This matrix separates **Implementation**, **Unit/Integration Tests**, and **Live Verification** honestly. No feature is marked `Live-verified` unless exercised against real external services.

**Verified Against Commit Baseline:** `55c5c2a` + Stage 2–7 hardening (`2026-11-28`)

| Capability | Implemented | Unit Tests | Live Integration | Evidence | Limitations |
|---|---|---|---|---|---|
| **Flagsmith REST (Mgmt v1/v2 + Edge)** | Yes | Passed (`test_flagsmith_client.py`) | **Live-verified** (`Project #56055`, `Dev #120019`) | `GET /api/v1/system/integrations/flagsmith/observability`, `phase1_live_proof.py` | Production `#120020` intentionally untouched |
| **Flagsmith CLI v2 (`v2.0.0`)** | Yes | Passed (`test_flagsmith_cli.py`, `test_flagsmith_gateway.py`) | **Live-verified** (container `flagsmith --version`, `evaluate`, `explain_identity`) | `CLI_EXPLAIN: smoke_cli_user OBSERVED_CLI_V2 count: 13` | Read-only by design; CLI mutations blocked at gateway |
| **Flagsmith MCP Discovery** | Yes | Passed (`test_flagsmith_mcp.py`, `test_governance_and_gateway_hardening.py`) | **Live-verified** (`https://mcp.flagsmith.com`, `54` tools) | `observability?probe_mcp=true` | Requires `FLAGSMITH_ORG_TOKEN` |
| **Flagsmith MCP Read** | Yes | Passed (`test_flagsmith_gateway.py`) | **Live-verified** (`list_project_features`) | `MCP_LIST_STRATEGY: mcp has_result: True` | Restricted by `MCP_AGENT_ALLOWLISTS` |
| **Flagsmith MCP Mutation** | Yes | Passed (`test_flagsmith_mcp.py`, `test_governance_and_gateway_hardening.py`) | **Unit-tested only** | `FlagsmithGateway.execute_mutation(..., strategy="mcp")` | Requires `PolicyEngine` + `approval_verified=True` + explicit `environment_name`; not exercised live in `phase1_live_proof.py` |
| **Approval Enforcement & Non-Self-Approval** | Yes | Passed (`test_approvals.py`, `test_auth_rbac.py`) | **Live-verified** (`requested_by_id != decided_by_id`, `409` replay) | `docs/phase1-live-proof-report.md` | Single-use SHA-256 `action_hash` |
| **Governance Kill Switch** | Yes | Passed (`test_governance_and_gateway_hardening.py`) | **Live-verified** (`releaseguard_agent_enabled` in `#120019`) | `/api/v1/system/governance`, `force_refresh=True` on mutations | Read-only Category A continues in `agent_halted` mode |
| **Metadata Write-Back (`rg:*` tags + desc)** | Yes | Passed (`test_flagsmith_writeback.py`) | **Live-verified** (dev flags) | `backend/app/services/flagsmith_writeback.py` | Preserves human text via `--- ReleaseGuard ---` delimiter |
| **Native Experiment Results (`/results/`)** | Yes | Passed (`test_flagsmith_client.py`) | **Live-verified** (`#506` `new_payment_flow`) | `docs/flagsmith/native-results-investigation.md` | ~180s `/results/refresh/` cooldown (`429`); `is_final=false` while running |
| **ReleaseGuard Bayesian Analytics** | Yes | Passed (`test_bayesian.py`, `test_experiments.py`) | **Live-verified** (on ingested dev cohorts) | `backend/app/analytics/bayesian.py` | 2-arm scope (`control` vs `treatment`); demo traffic is `SIMULATED` |
| **Flagsmith Native Audit Log** | Yes | Passed (`test_flagsmith_audit.py`) | **Live-verified (Free Plan = 0 entries)** | `/api/v1/audit-logs/flagsmith` (`available: true, total: 0`) | Flagsmith Cloud Free plan retains `0` native audit entries; UI labels `UNAVAILABLE_FROM_FLAGSMITH` vs `RELEASEGUARD_RECORDED` |
| **Self-Hosted Flagsmith (`:8200`)** | Yes | N/A | **Optional / Startup-tested** | `docker-compose.flagsmith-local.yml` | Isolated `flagsmith-postgres` healthy; cold Django migrations take ~60–90s (`start_period: 90s`). Flag & experiment parity on self-hosted unverified live |
| **Fresh-Clone Docker Startup** | Yes | N/A | **Live-verified** (`rg_fresh_test` temp clone) | All 5 containers healthy, Alembic `0015_gemini_35_default (head)` | External integrations remain disconnected until `.env` tokens are supplied |
| **GitHub PR #506 / Live Proof** | Yes | N/A | **Live-verified** (`phase1_live_proof.py`) | `docs/phase1-live-proof-report.md` | `#506` is Flagsmith Experiment ID (`new_payment_flow`); GitHub PRs are created & closed cleanly on `Pravin98651/ReleaseGaurd-AI` |

# ReleaseGuard AI — Engineering Code Walkthrough

This walkthrough maps **ReleaseGuard AI**'s six core subsystems directly to verified source files and symbols, followed by 12 anticipated judge Q&As.

---

## 1. Core Subsystem Architecture

### Subsystem 1: LangGraph Supervisor & Specialist Agents (AI Proposes, Never Executes)
- **Entry & Routing:** `ReleaseGuardSupervisor` (`backend/app/agents/supervisor.py`) builds a LangGraph `StateGraph` and routes prompts via `route_specialist(user_prompt, specialist_hint)` to `pr_agent`, `flag_agent`, or `experiment_agent` (`backend/app/agents/specialists/`).
- **Manual Function Calling Only:** Gemini (`google-genai`) runs with Automatic Function Calling disabled (`AFC = Disabled`). Every proposed tool call is intercepted by `_check_scope_violation(...)` and `PolicyEngine.classify_action(...)` before any external mutation occurs.
- **Untrusted Input Sandboxing:** PR diffs and user prompts are wrapped in XML delimiters so untrusted repo content cannot hijack tool routing.
- **Fail-Closed Flagsmith Governance (`backend/app/services/agent_governance.py`):** `get_agent_governance_state()` evaluates `releaseguard_agent_enabled` and `category_b_requires_confirmation` with an 8s TTL cache (`FLAGSMITH_GOVERNANCE_CACHE_TTL_SECONDS`). If `releaseguard_agent_enabled` is off or Flagsmith is unreachable, `PolicyEngine.assert_agent_governance_allows_mutation(...)` blocks Category B/C mutations (`503 AGENT_HALTED`) and writes an `AuditLog` entry. Flagsmith can only tighten (never loosen) policy.

### Subsystem 2: PolicyEngine, Approval Gate & Live Execution Verification
- **Policy Categories (`backend/app/services/policy_engine.py`):**
  - `FORBIDDEN`: `github.merge_pr`, `github.force_push`, `github.push_main` (`403` blocked).
  - `Category A`: Read/analyze operations (auto-executed and audited).
  - `Category B`: Non-production flag updates & GitHub Draft PRs (`draft=True`).
  - `Category C`: Production toggles, rollouts, rollbacks, flag archival/deletion, and `promote_experiment_winner` — always require human approval.
- **Non-Self-Approval & Replay Protection (`backend/app/agents/approval_executor.py`):**
  - `execute_approval_request(...)` enforces `requested_by_id != decided_by_id`, verifies `SHA-256` `action_hash`, rejects replays (`409 ApprovalConflictError`), runs `capture_expected_precondition(...)` / `_run_revalidation(...)` to catch live drift (`409 PreconditionDriftError`), executes the mutation, and calls `_run_post_verification(...)` (`verify_live_state()`).

### Subsystem 3: Unified Flagsmith Gateway (REST + CLI v2 + Official MCP + Self-Hosted)
- **Unified Gateway (`backend/app/integrations/flagsmith_gateway.py`):** `FlagsmithGateway` preserves deterministic REST (`FlagsmithClient`) as the default while routing `strategy="cli"` (`FlagsmithCLIAdapter`) and `strategy="mcp"` (`FlagsmithMCPManager`), enforcing idempotency deduplication, `PolicyEngine.assert_agent_governance_allows_mutation(..., force_refresh=True)`, drift checks, and mandatory REST `verify_live_state()` readback.
- **REST Client (`backend/app/integrations/flagsmith_client.py`):** Wraps Flagsmith Management API v1/v2 (`use_v2_feature_versioning` draft/publish workflow), Edge API evaluation, segment targeting, and experiment `/results/` + `/results/refresh/`.
- **Flagsmith CLI v2 (`backend/app/integrations/flagsmith_cli.py`):** Executes the pinned `/usr/local/bin/flagsmith` (`v2.0.0`) binary via `subprocess.run(..., shell=False)` with strict argument validation, timeouts, output caps, and secret scrubbing. Used for read-only listing and identity evaluation (`POST /api/v1/flagsmith/identities/explain` with `transport="cli"` -> `OBSERVED_CLI_V2`). CLI mutations are disabled at the gateway.
- **Official Flagsmith MCP (`backend/app/integrations/flagsmith_mcp.py`):** Connects over Streamable HTTP (`https://mcp.flagsmith.com`) with `Api-Key` auth, discovering `54` tools. Enforces per-agent allowlists (`MCP_AGENT_ALLOWLISTS`: `pr_agent` read-only, `flag_agent`, `experiment_agent`, `identity_explainer`, `cleanup_agent`, `supervisor`), JSON Schema validation, and requires `PolicyEngine` + `approval_verified=True` (and explicit `environment_name`) for mutating tools (`MCP_MUTATING_TOOLS`).
- **NovaShop SDK Event Path (`demo-app/backend/app/flagsmith_service.py`):** Instantiates `Flagsmith(..., enable_events=True)` and emits `track_exposure_event(...)` + `track_event(event=..., identifier=...)` + `flush_events()` so Flagsmith Cloud's native `/results/` endpoint populates `variants` and `inference` (`chance_to_win`, `lift`, `ci_low`, `ci_high`).

### Subsystem 4: Deterministic Bayesian Decision Engine & Native Reconciliation
- **Pure-Python Beta-Binomial (`backend/app/analytics/bayesian.py`):** `aggregate_experiment_events(...)` deduplicates by `event_id` and attributes each user to their earliest `feature_variation_assigned` arm. `run_bayesian_analysis(...)` and `analyze_experiment_events(...)` compute conjugate $\text{Beta}(1+k, 1+n-k)$ posteriors over `50,000` Monte Carlo draws, 95% credible intervals, expected loss, and `compute_frequentist_z_test(...)`.
- **Mandatory Gates (`backend/app/analytics/recommendations.py`):**
  - `min_exposures = 100` unique participants per arm (`INSUFFICIENT_DATA` -> `409 EXPERIMENT_NOT_READY`).
  - Guardrails (`payment_failed`, `checkout_abandoned`) checked against `GuardrailThresholds` (`GUARDRAIL_BREACHED` -> `409`).
  - `map_flagsmith_native_results(...)` + `reconcile_native_and_local_results(...)` compare Flagsmith native `chance_to_win` against local `prob_treatment_beats_control`. `evaluate_experiment_readiness(...)` downgrades `is_ready_for_winner_decision` to `False` if native and local results disagree.

### Subsystem 5: GitHub PR Intelligence & PatchValidator
- **Code & Diff Validation (`backend/app/services/patch_validator.py`):** `PatchValidator` runs inside `build_scrubbed_env(...)` to verify `sha_ok`, `_is_binary_content(...)`, Python `ast.parse`, and `_check_balanced_js_ts(...)` before any Draft PR (`draft=True`) is opened on GitHub.
- **Zero Auto-Merge:** ReleaseGuard never merges PRs or pushes to `main`.

### Subsystem 6: Flag Lifecycle & Automated Cleanup
- **State Machine (`backend/app/api/v1/flag_health.py`, `backend/app/services/flagsmith_service.py`):** Tracks flags from `PROPOSED -> CREATED -> ACTIVE -> EXPERIMENTING -> PROMOTED -> CLEANUP_RECOMMENDED -> CLEANUP_PR_CREATED -> CLEANUP_APPROVED -> CLEANED_UP`.
- **AST/TSX Cleanup Draft PR & Pre-Retirement Gate:** Generates validated Draft PRs removing stale flag branches while preserving the winning path, and blocks flag archival (`409 CLEANUP_PRECONDITION_UNMET`) until zero `code_references` remain.

---

## 2. Judge Q&A (12 Questions)

1. **Q: Why use Flagsmith instead of building your own flag store?**  
   **A:** Flagsmith provides production-grade Edge evaluation, v2 feature versioning, trait segments, multivariate allocations, and native experimentation (`/results/`). ReleaseGuard AI adds the AI reasoning, Bayesian guardrail gates, and cross-system GitHub + Flagsmith governance layer on top.
2. **Q: How do you prevent Gemini from hallucinating a production rollout?**  
   **A:** Gemini runs with `AFC = Disabled`. It can only emit structured tool proposals validated by Pydantic v2 and `PolicyEngine.classify_action`. Production mutations and winner promotions are `Category C` and always pause for human approval (`202 Accepted`).
3. **Q: What stops the same engineer from requesting and approving their own rollout?**  
   **A:** `execute_approval_request` (`backend/app/agents/approval_executor.py`) enforces `requested_by_id != decided_by_id` at the API and executor boundary.
4. **Q: What if someone changes the flag in the Flagsmith UI while an approval is pending?**  
   **A:** `capture_expected_precondition` records a snapshot when the approval is created; `_run_revalidation` re-reads live Flagsmith state before execution and aborts with `409 PreconditionDriftError` if it drifted.
5. **Q: Can an approval be replayed?**  
   **A:** No. Approvals are `SHA-256` `action_hash`-bound and single-use; replaying an executed approval returns `409 ApprovalConflictError`.
6. **Q: Why do you have both Flagsmith native `/results/` and a local Beta-Binomial engine?**  
   **A:** Flagsmith native `/results/` tracks primary conversion metrics and `chance_to_win`, while our pure-Python Beta-Binomial engine adds mandatory `min_exposures = 100`, `payment_failed` / `checkout_abandoned` guardrail breaches, expected-loss thresholds, and a 7-point readiness checklist. Both are reconciled in `reconcile_native_and_local_results`, and disagreement blocks winner promotion.
7. **Q: Is the LLM involved in calculating win probability or p-values?**  
   **A:** Never. All statistics in `backend/app/analytics/bayesian.py` are deterministic pure Python (`math`, `random.Random` with configurable seed).
8. **Q: How do you handle synthetic demo traffic vs real telemetry?**  
   **A:** NovaShop simulator cohorts (`sim_*`) are tagged `synthetic_test_traffic: True`, separated in `telemetry_totals`, badged `SIMULATED` in the UI, and restricted to `development`.
9. **Q: Why does `new_payment_flow` (`#506`) replace `checkout_experience_v2` (`#503`) as the main demo?**  
   **A:** `#506` is a clean 2-arm experiment (`control` vs `express_token_v2` on `payment_completed`), matching our two-arm Bayesian engine without unattributed third-arm events. `#503` (3-arm) remains documented outside the main demo path.
10. **Q: How do you ensure AI-generated PRs or cleanup PRs don't break the build?**  
    **A:** `PatchValidator` validates syntax/AST and balanced JS/TS braces in an isolated temp workspace, and ReleaseGuard only opens `draft=True` PRs for human review.
11. **Q: How does ReleaseGuard prevent deleting a flag that is still referenced in code?**  
    **A:** `request-delete` checks the Flag Health AST/TSX scan and returns `409 CLEANUP_PRECONDITION_UNMET` while `code_references` remain.
12. **Q: What happens if Flagsmith Edge API is momentarily slow after a v2 publish?**  
    **A:** `verify_live_state` polls Edge convergence and records both Management and Edge readback in the immutable `AuditLog` so operators see verified state, not assumptions.
13. **Q: What if Flagsmith is down or unreachable?**  
    **A:** `get_agent_governance_state()` fails closed: all mutating Category B/C actions are blocked (`503 AGENT_HALTED`), an `AuditLog` entry is recorded, and the UI displays a persistent halted banner with an "Open in Flagsmith" link. Read-only Category A analysis continues in `agent_halted` mode.
14. **Q: Can a Flagsmith flag loosen your PolicyEngine?**  
    **A:** Never. `PolicyEngine.evaluate_action` uses `bool(env_floor or flag_value)` for `category_b_requires_confirmation` and never lets any flag disable `Category C`, `FORBIDDEN_ACTIONS`, non-self-approval, or drift checks.
15. **Q: How do you keep Flagsmith in sync with ReleaseGuard lifecycle state?**  
    **A:** `write_back_lifecycle_to_flagsmith` (`backend/app/services/flagsmith_writeback.py`) sets `rg:*` project tags and merges a delimited `--- ReleaseGuard ---` block into the feature description while preserving human text.
16. **Q: Why use scheduled audit-log polling instead of webhooks or native Change Requests?**  
    **A:** Our stack runs locally in Docker (no public webhook tunnel), and our Flagsmith Free plan (`#41822`) does not include native Change Requests (Scale-Up/Enterprise only). Polling reuses `fetch_flagsmith_audit_logs` cleanly without new infrastructure.
17. **Q: Can Official Flagsmith MCP bypass PolicyEngine or human approval?**  
    **A:** Never. `FlagsmithMCPManager.call_tool` enforces `MCP_AGENT_ALLOWLISTS` (for example, `pr_agent` is read-only), validates arguments against the discovered JSON Schema, calls `PolicyEngine.assert_agent_governance_allows_mutation(..., force_refresh=True)`, and requires `approval_verified=True` plus an explicit `environment_name` for any tool in `MCP_MUTATING_TOOLS`.
18. **Q: Why support REST, CLI v2, and Official MCP together?**  
    **A:** REST (`FlagsmithClient`) is the deterministic default for mutations, v2 versioning, experiments, and external readback (`verify_live_state()`). CLI v2 provides container-native diagnostics and identity evaluation (`OBSERVED_CLI_V2`). Official MCP provides schema-discovered, allowlisted AI tool interaction.
19. **Q: What happens if a mutation succeeds but external state readback fails?**  
    **A:** `FlagsmithGateway.execute_mutation` sets `verified=False`, populates `error` with the mismatch details, and writes `AuditStatus.FAILED` to `AuditLog` — it never reports an unverified external state as `verified=True`.
20. **Q: What does self-hosted Flagsmith mode support?**  
    **A:** [`docker-compose.flagsmith-local.yml`](../docker-compose.flagsmith-local.yml) provides an isolated `flagsmith-postgres` + `flagsmith/flagsmith:latest` stack on port `8200` with `FLAGSMITH_SELF_HOSTED_*` overrides. Self-hosted mode is intended for feature flags and targeting; experiment analytics are live-verified on Flagsmith Cloud only.

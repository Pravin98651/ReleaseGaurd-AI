# Security Policy

## Architectural Security Boundaries

ReleaseGuard AI is built around fail-closed release governance:

1. **AI Cannot Execute Mutations Directly (`AFC = Disabled`):** Gemini operates strictly in manual function-calling mode inside `ReleaseGuardSupervisor`.
2. **PolicyEngine Enforcement (`backend/app/services/policy_engine.py`):**
   - `FORBIDDEN` actions (`github.merge_pr`, `github.force_push`, `github.push_main`) are permanently blocked (`403`).
   - `Category C` actions (production flag mutations, rollouts, rollbacks, flag deletions/archivals, experiment winner promotions) always require single-use `SHA-256` hash-bound approval.
   - `requested_by_id != decided_by_id` is enforced at both API and executor boundaries.
3. **Fail-Closed Flagsmith Kill Switch (`backend/app/services/agent_governance.py`):** Protected mutations force-refresh `releaseguard_agent_enabled` immediately before execution and block (`503 AGENT_HALTED`) if disabled or unreachable. Flagsmith governance flags can never loosen PolicyEngine restrictions.
4. **Encrypted Integration Credentials & Redaction:** Tokens are encrypted at rest via Fernet (`ENCRYPTION_KEY`) and scrubbed from subprocess/MCP/HTTP logs.
5. **CLI & MCP Sandboxing:** `FlagsmithCLIAdapter` runs with `shell=False` and strict argument validation (no arbitrary shell commands). `FlagsmithMCPManager` enforces per-agent tool allowlists and JSON Schema validation.

## Reporting a Vulnerability

If you discover a security issue, **do not open a public issue with exploit details or exposed secrets**. Contact the repository maintainers privately via GitHub Security Advisories or private direct message, and rotate any affected tokens immediately.

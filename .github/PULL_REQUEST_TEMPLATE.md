## Summary

Describe the problem solved, architecture impact, and Flagsmith/PolicyEngine implications of this change.

## Safety & Governance Checklist

- [ ] No hardcoded secrets, API keys, tokens, or `.env` files introduced.
- [ ] `PolicyEngine` categories (`A` / `B` / `C` / `FORBIDDEN`), non-self-approval (`requested_by_id != decided_by_id`), and drift checks remain intact.
- [ ] Any Flagsmith governance flag only tightens (never loosens) safety gates.
- [ ] Documentation updated if environment variables, routes, or capabilities changed.

## Verification Run Locally

- [ ] Backend: `pytest -q backend/tests`
- [ ] Demo App: `PYTHONPATH=demo-app/backend pytest -q demo-app/tests`
- [ ] Frontend: `cd frontend && npx tsc --noEmit && npm run lint && npx vitest run`

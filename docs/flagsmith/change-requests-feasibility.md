# Flagsmith Native Feature Change Requests — Feasibility Check

**Date:** 2026-11-27  
**Project / Organisation:** Project `#56055`, Organisation `#41822`  
**Observed Plan (`GET /api/v1/organisations/41822/`):** `subscription.plan = "free"` (`has_active_billing_periods = false`, `max_seats = 1`, `max_api_calls = 50000`).  
**Probed Endpoints:**
- `POST /api/v1/environments/{dev_env_key}/feature-change-requests/` -> `404 Not Found`
- `GET /api/v1/projects/56055/change-requests/` -> `200 {"count": 0, "results": []}`

## Decision

Per Flagsmith's documentation and observed organisation plan (`free`), **Feature Change Requests** require a **Scale-Up** or **Enterprise** plan and are **not available** on our Free plan.

Per Item 8 instructions:
- We **did not** mock native Flagsmith Change Requests.
- ReleaseGuard AI enforces its own four-eyes (`requested_by_id != decided_by_id`), `SHA-256` hash-bound, single-use `Category C` approval workflow and drift detection (`409 PreconditionDriftError`).

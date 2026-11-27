# Flagsmith State Write-Back (Tags & Delimited Description)

ReleaseGuard AI writes lifecycle transitions back to Flagsmith features so Flagsmith remains the visible system of record:

1. **Project Tags (`POST /projects/{id}/tags/`):**
   - Idempotently creates `rg:managed` and lifecycle tags (`rg:experimenting`, `rg:promoted`, `rg:cleanup-recommended`, `rg:cleanup-pr-created`, `rg:cleaned-up`).
   - Replaces only `rg:*` lifecycle tags on the feature while preserving all human-created tags.
2. **Delimited Feature Description (`PATCH /projects/{id}/features/{fid}/`):**
   - Updates a bounded block between `--- ReleaseGuard ---` and `--- /ReleaseGuard ---` with `lifecycle_status`, `last_decision`, `draft_pr`, `approver` (display name only), and `updated_at`.
   - Human-written text outside the markers is preserved verbatim.
3. **Policy & Failure Handling:**
   - Routed as `Category B` non-production metadata and recorded in `audit_logs` (`flagsmith.state_writeback`).
   - Write-back failures are logged and audited as warnings and never fail the primary release or cleanup workflow.

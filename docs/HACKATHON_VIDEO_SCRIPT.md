# ReleaseGuard AI — Three-Minute Hackathon Demo Script

**Target Duration:** `3:00` (~420 words)  
**Core Screens (6):** `/dashboard`, `/pull-requests`, `/flagsmith` (+ NovaShop `:3001`), `/experiments`, `/approvals`, `/progressive-delivery` (or `/flag-health`).  
**Main Demo Experiment:** Flagsmith `#506` (`new_payment_flow` — 2 arms: `control` vs `express_token_v2`, metric `payment_completed`).  
*(Note: 3-arm `#503` `checkout_experience_v2` is kept outside the main demo path.)*

| Flagsmith (System of Record) | ReleaseGuard AI (Governance & Control Plane) |
|---|---|
| Stores flags, v2 versions, segments, and native `/results/`. | Enforces `PolicyEngine` (A/B/C), non-self-approval, and drift checks (`409`). |
| Evaluates identities via Edge & SDKs (`enable_events=True`). | Runs Beta-Binomial posteriors, reconciles native `/results/`, and opens Cleanup Draft PRs. |

---

### 0:00–0:25 — Control Plane & Objective (`/dashboard`)
- **Action:** Show `/dashboard`, select `Pravin98651/ReleaseGaurd-AI`, click **Use NovaShop checkout template**, launch workflow.
- **Narration:** *"Teams ship fast, yet releases still break between code review, feature flags, experiments, and cleanup. ReleaseGuard AI unifies all six in one fail-closed control plane where Gemini proposes, Python math decides, and a PolicyEngine gates every mutation."*

### 0:25–0:50 — GitHub PR Intelligence (`/pull-requests`)
- **Action:** Show synced PR, 7-dimension risk findings, Flagsmith flag recommendation, and `PatchValidator` status.
- **Narration:** *"Gemini runs with Automatic Function Calling disabled—it never mutates GitHub or Flagsmith directly. It scores PR risk across 7 dimensions, recommends Flagsmith flags, validates patches with `PatchValidator`, and only opens Draft PRs (`draft=True`), never merging to `main`."*

### 0:50–1:20 — Flagsmith Hub & NovaShop (`/flagsmith` & `:3001`)
- **Action:** Show Flagsmith Project `#56055` (`Development #120019`), `new_payment_flow` (`#304846`), Identity Variation Explainer, and NovaShop `:3001`.
- **Narration:** *"ReleaseGuard connects to Flagsmith Cloud Project `#56055` using Management v2 versioning and Edge evaluation. Our Identity Explainer evaluates live against Flagsmith Edge, while NovaShop (`:3001`) evaluates `new_payment_flow` (`control` vs `express_token_v2`) via the Flagsmith SDK with `enable_events=True`."*

### 1:20–1:55 — Experiments & Native Reconciliation (`/experiments`)
- **Action:** Select `#506` (`new_payment_flow`). Highlight `Simulated` badge for NovaShop synthetic traffic, Flagsmith Native Results + Reconciliation panel, and readiness gates.
- **Narration:** *"Synthetic NovaShop cohorts (`synthetic_test_traffic: True`) flow both to Flagsmith's Events API and our pure-Python Beta-Binomial engine. Watch the safety gates: under 100 users/arm blocks promotion (`409`), a `payment_failed` spike triggers rollback (`409`), and once 120+/arm pass with Flagsmith Native `/results/` aligned, promotion unlocks (`202`)."*

### 1:55–2:25 — Kill Switch & Category C Approval (`/approvals` & `/audit-logs`)
- **Action:** Briefly toggle `releaseguard_agent_enabled` off -> show persistent halted banner (`503 AGENT_HALTED`), turn back on -> independent Reviewer approves -> click **Verify in Flagsmith Audit** ("Flagsmith confirms") on `/audit-logs`.
- **Narration:** *"Flagsmith even governs the agent itself: turning off `releaseguard_agent_enabled` halts all mutating actions fail-closed (`503`), while never being able to loosen `Category C`. With the switch back on, an independent reviewer approves (`requested_by_id != decided_by_id`, single-use `SHA-256`) and `/audit-logs` checks Flagsmith directly."*

### 2:25–3:00 — Live Readback, Rollout & Cleanup (`/progressive-delivery` & `/flag-health`)
- **Action:** Show `verify_live_state()` Edge readback (`100% express_token_v2`) and Cleanup Draft PR / `409` pre-retirement gate.
- **Narration:** *"After approval, `approval_executor` updates Flagsmith and verifies live Edge readback (`verify_live_state()`). Finally, ReleaseGuard opens an AST/TSX Cleanup Draft PR (`draft=True`) and blocks flag archival (`409`) until zero code references remain."*

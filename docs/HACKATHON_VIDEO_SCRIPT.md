# ReleaseGuard AI — Three-Minute Hackathon Demo Script

**Target Duration:** `3:00` (~400 words)  
**Main Demo Experiment:** Flagsmith `#506` (`new_payment_flow` — 2 arms: `control` vs `express_token_v2`, metric `payment_completed`, Development `#120019`)  
*(Note: 3-arm `#503` `checkout_experience_v2` is kept outside the main demo path.)*

---

## 6-Beat Screen-by-Screen Script

### Beat 1 — Problem & Product Introduction (`0:00–0:20`) — `/dashboard`
- **Action:** Show `/dashboard` with `Pravin98651/ReleaseGaurd-AI` selected and Flagsmith governance active.
- **Narration:** *"Teams ship fast, yet releases break between PR review, feature flags, experiments, and cleanup. ReleaseGuard AI unifies all six in one fail-closed control plane where Gemini reasons, deterministic Python math decides, and Flagsmith governs both feature rollouts and the AI agent itself."*

### Beat 2 — AI PR Review (`0:20–0:55`) — `/pull-requests`
- **Action:** Open synced PR on `Pravin98651/ReleaseGaurd-AI`; show 7-dimension risk score, Flagsmith flag opportunity (`new_payment_flow`), and `PatchValidator` checks.
- **Narration:** *"Gemini runs with Automatic Function Calling disabled—it proposes structured actions and opens Draft PRs (`draft=True`), never merging to `main`. Here it scores PR risk across 7 dimensions and recommends wrapping the checkout change in a Flagsmith flag."*

### Beat 3 — Feature Flag & Experiment (`0:55–1:35`) — `/flagsmith` & `/experiments`
- **Action:** Show `new_payment_flow` (`#304846`) in Flagsmith Project `#56055` (`Development #120019`), then switch to `/experiments` (`#506`). Point out the **`Simulated`** badge on NovaShop cohorts, Control vs Treatment conversion rates, and the Flagsmith Native `/results/` + Beta-Binomial Reconciliation panel.
- **Narration:** *"Simulated NovaShop cohorts (`synthetic_test_traffic: True`) flow to both Flagsmith's Events API and our pure-Python Beta-Binomial engine. Below 100 exposures/arm blocks promotion (`409`), a `payment_failed` spike blocks (`409`), and once 120+/arm pass with Flagsmith Native `/results/` aligned, promotion unlocks (`202`)."*

### Beat 4 — Human Approval (`1:35–2:05`) — `/approvals`
- **Action:** Show the pending `Category C` `promote_experiment_winner` request (SHA-256 `action_hash`), approve as independent Reviewer (`reviewer@releaseguard.local`, `requested_by_id != decided_by_id`).
- **Narration:** *"Protected mutations are Category C: single-use, SHA-256 hash-bound, drift-checked against live Flagsmith state, and blocked from self-approval (`requested_by_id != decided_by_id`)."*

### Beat 5 — ReleaseGuard Kill Switch (`2:05–2:35`) — Flagsmith UI + `/approvals` or `/dashboard`
- **Action:** Toggle `releaseguard_agent_enabled` **OFF** in Flagsmith (`Development #120019`), trigger a protected mutation, show the fail-closed `503 AGENT_HALTED` block and persistent halted banner, then toggle `releaseguard_agent_enabled` back **ON** and show normal operation resuming.
- **Narration:** *"Flagsmith governs ReleaseGuard itself: disabling `releaseguard_agent_enabled` immediately halts all mutating Category B/C actions (`503 AGENT_HALTED`), while never allowing any flag to loosen Category C or `FORBIDDEN` gates. Re-enabling resumes operation."*

### Beat 6 — Verified Outcome & Conclusion (`2:35–3:00`) — `/audit-logs` & `/flag-health`
- **Action:** Show `verify_live_state()` Edge readback (`100% express_token_v2`), the `RELEASEGUARD_RECORDED` audit entry, and the Cleanup Draft PR / `409` pre-retirement gate.
- **Narration:** *"Every approved mutation is read back from Flagsmith Management + Edge (`verify_live_state()`), recorded in our immutable audit trail, and followed by an AST/TSX Cleanup Draft PR that blocks flag archival (`409`) until code references reach zero."*

---

## Recording & Submission Checklists

### Pre-Recording Checklist
- [ ] All 5 Docker services healthy (`docker compose ps`)
- [ ] Flagsmith Cloud `#56055` (`Development #120019`) has `releaseguard_agent_enabled=true` and `new_payment_flow` (`#506`) in `running` state
- [ ] Pre-seed `#506` demo traffic and trigger Flagsmith `/results/refresh/` (>180s before recording if needed) so native metrics are populated
- [ ] Confirm no secrets or `.env` files are visible on screen; set browser zoom to `110%`

### Upload & Insertion Checklist
- [ ] Record 1080p MP4/WebM (~3:00) with stopwatch
- [ ] Upload video (YouTube Unlisted / Loom / Google Drive public link) and verify playback in an incognito window
- [ ] Replace `<DEMO_VIDEO_URL>` in [`README.md`](../README.md) with the verified URL
- [ ] Paste the same URL into the WeMakeDevs hackathon submission form

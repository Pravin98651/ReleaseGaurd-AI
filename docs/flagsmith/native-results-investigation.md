# Flagsmith Native Experiment Results Investigation

**Date:** 2026-11-27  
**Environment:** Flagsmith Development (`#120019`)  
**Target Experiment:** `#506` (`new_payment_flow`, 2 arms: `control`, `express_token_v2`, metric `#487` `payment_completed`)

## 1. Problem Statement

`GET /environments/{env_key}/experiments/{id}/results/` previously returned empty variant counts (`variants: {}`, `inference: {}`, `is_final: false`), causing ReleaseGuard AI's experiment analysis UI to rely solely on its local PostgreSQL `experiment_events` table and Python Beta-Binomial engine (`backend/app/analytics/bayesian.py`).

## 2. Hypotheses Tested & Observed Evidence

### (a) Data Warehouse & Native Experimentation Support
- **Check:** Called `FlagsmithClient.probe_experiment_capability(FLAGSMITH_DEV_ENV_KEY)`.
- **Observed Response (redacted):**
  ```json
  {
    "analytics_mode": "flagsmith_native",
    "native_supported": true,
    "status_code": 200,
    "details": {
      "count": 4,
      "status_counts": { "created": 0, "running": 4, "paused": 0, "completed": 0 }
    }
  }
  ```
- **Conclusion:** Flagsmith Cloud natively supports experimentation and event ingestion in Development (`#120019`) without requiring an external warehouse connection.

### (b) SDK Event Tracking Path (`enable_events` and `track_event` signature)
- **Check:** Inspected `flagsmith` Python SDK `6.7.0` in `demo-backend` (`Flagsmith.__init__` and `Flagsmith.track_event`) alongside `demo-app/backend/app/flagsmith_service.py`.
- **Root Cause Found (2 bugs):**
  1. `Flagsmith.__init__` defaults `enable_events: bool = False`. `demo-app/backend/app/flagsmith_service.py` instantiated `Flagsmith(environment_key=...)` without `enable_events=True`, so `track_exposure_event` / `track_event` raised `ValueError` ("Events tracking is not enabled") which was silently caught by `except Exception:`.
  2. `Flagsmith.track_event(event=..., identifier=...)` in SDK `6.7.0` uses parameter name `event` (not `event_name`). `flagsmith_service.py` called `track_event(identifier=..., event_name=...)`, raising `TypeError`.
- **Verification:** Fixed both in `demo-app/backend/app/flagsmith_service.py` (`enable_events=True`, `event=event_name`) and sent 260 identities (`control`: 122, `express_token_v2`: 139) with `track_exposure_event` + `track_event(event="payment_completed")` + `flush_events()`.
- **Observed Ingestion Response:** `https://events.api.flagsmith.com/v1/events` returned **`HTTP 202`**.

### (c) Metric & Event Name Alignment
- **Check:** Listed experiment `#506` via Management API.
- **Observed:** Metric `487` has `metric_name: "payment_completed"`, `aggregation: "occurrence"`, `direction: "up"`, `expected_direction: "increase"`.
- **Conclusion:** Sending `event="payment_completed"` matches metric `487` directly.

### (d) `is_final: false` vs Populated `variants` & `inference`
- **Check:** Triggered `POST /environments/{env_key}/experiments/506/results/refresh/` (`HTTP 202`) and polled `GET /environments/{env_key}/experiments/506/results/` (`HTTP 200`).
- **Observed Response (redacted):**
  ```json
  {
    "available": true,
    "status_code": 200,
    "results": {
      "results": {
        "as_of": "2026-11-27T09:22:01.206671Z",
        "last_error_at": null,
        "refresh_requested_at": "2026-11-27T09:22:01.092312Z",
        "payload": {
          "metrics": [
            {
              "variants": {
                "control": { "n": 122, "sum": 16.0, "sum_squares": 16.0 },
                "express_token_v2": { "n": 139, "sum": 46.0, "sum_squares": 46.0 }
              },
              "inference": {
                "express_token_v2": {
                  "lift": 1.5233812949640286,
                  "ci_low": 0.22046037426369258,
                  "ci_high": 2.8263022156643647,
                  "chance_to_win": 0.9890356076756331
                }
              },
              "metric_id": 487
            }
          ],
          "srm_p_value": null
        },
        "is_final": false
      }
    }
  }
  ```
- **Conclusion:** `variants` and `inference` (`lift`, `ci_low`, `ci_high`, `chance_to_win`) **populate** once `enable_events=True` and `flush_events()` + `results/refresh/` run. `is_final` remains `false` while the experiment is in `running` state (it only becomes `true` after the experiment ends).

### (e) Identity Consistency
- `track_exposure_event(identifier=user_id, ...)` and `track_event(identifier=user_id, ...)` must use the exact same `identifier` so Flagsmith attributes conversions to exposed identities.

### (f) Refresh Cooldown Rate Limit
- Calling `POST /environments/{env_key}/experiments/{id}/results/refresh/` within ~180 seconds of a previous refresh returns **`HTTP 429`**:
  `{"detail": "A refresh was requested recently. Try again later. Expected available in 103 seconds."}`.

## 3. Resolution (Branch A)

1. Fixed `demo-app/backend/app/flagsmith_service.py` (`enable_events=True`, `event=event_name`).
2. Updated `backend/app/analytics/recommendations.py` to extract native `variants` and `inference` (`chance_to_win`, `lift`, `ci_low`, `ci_high`), compute reconciliation against ReleaseGuard's local Beta-Binomial engine, and downgrade `is_ready_for_winner_decision` if Flagsmith native results and local results disagree.
3. Added a **Flagsmith Native Results & Reconciliation** panel and manual refresh button to `frontend/app/experiments/page.tsx`.

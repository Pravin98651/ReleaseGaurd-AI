# Flagsmith Dashboard Deep-Link Patterns

Confirmed from the official Flagsmith frontend router (`Flagsmith/flagsmith/frontend/web/routes.js`) and Project `#56055` (`Development #120019`):

- **Base URL:** `FLAGSMITH_UI_BASE_URL` (default: `https://app.flagsmith.com`)
- **Environment (Features list):**
  `{base}/project/{project_id}/environment/{environment_key}/features`
  Example: `https://app.flagsmith.com/project/56055/environment/aM4BpLQybVaAJ4XYFWKinY/features`
- **Feature (Flag detail):**
  `{base}/project/{project_id}/environment/{environment_key}/features?feature={feature_id}`
  Example (`new_payment_flow`, `#304846`): `https://app.flagsmith.com/project/56055/environment/aM4BpLQybVaAJ4XYFWKinY/features?feature=304846`
- **Experiment Detail:**
  `{base}/project/{project_id}/environment/{environment_key}/experiments/{experiment_id}`
  Example (`#506`): `https://app.flagsmith.com/project/56055/environment/aM4BpLQybVaAJ4XYFWKinY/experiments/506`
- **Segment Detail:**
  `{base}/project/{project_id}/segments/{segment_id}`
  Example (`rg_internal_testers`): `https://app.flagsmith.com/project/56055/segments/{segment_id}`
- **Project Audit Log:**
  `{base}/project/{project_id}/audit-log`

If any required ID (`project_id`, `environment_key`, `feature_id`, `experiment_id`, `segment_id`) is missing, ReleaseGuard hides the link rather than rendering a broken URL.

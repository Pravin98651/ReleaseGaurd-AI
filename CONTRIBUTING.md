# Contributing to ReleaseGuard AI

Thank you for contributing to ReleaseGuard AI!

## Local Setup

1. Copy `.env.example` to `.env` and fill in your local configuration (`SECRET_KEY`, `AUTH_OPERATOR_PASSWORD`, `EVENT_INGEST_KEY`, and optional Gemini/GitHub/Flagsmith keys).
2. Boot the full 5-service stack with Docker Compose:

```bash
docker compose up -d --build
```

## Running Tests & Checks

### Windows (PowerShell)
```powershell
backend\.venv\Scripts\pytest.exe -q backend\tests
$env:PYTHONPATH = "demo-app/backend"; backend\.venv\Scripts\pytest.exe -q demo-app\tests
cd frontend; npx tsc --noEmit; npm run lint; npx vitest run
```

### Linux / macOS
```bash
backend/.venv/bin/pytest -q backend/tests
PYTHONPATH=demo-app/backend backend/.venv/bin/pytest -q demo-app/tests
cd frontend && npx tsc --noEmit && npm run lint && npx vitest run
```

## Coding & Safety Standards
- Keep business logic in `backend/app/services/` or `backend/app/analytics/`, and keep API routers thin.
- Never weaken `PolicyEngine`, non-self-approval, single-use `action_hash`, or drift checks.
- Do not commit `.env`, `.db` files, build outputs, or secrets.

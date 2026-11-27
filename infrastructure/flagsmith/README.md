# Optional Self-Hosted Flagsmith Deployment

This stack runs an **independent** local Flagsmith instance using the official `flagsmith/flagsmith` image and its own isolated `flagsmith-postgres` database (`flagsmith_pgdata` volume). It does **not** touch ReleaseGuard's PostgreSQL database or Flagsmith Cloud configuration.

## 1. Start Self-Hosted Flagsmith

```bash
cp infrastructure/flagsmith/.env.example infrastructure/flagsmith/.env
docker compose -f docker-compose.flagsmith-local.yml --env-file infrastructure/flagsmith/.env up -d
```

Verify health:

```bash
curl -s http://localhost:8200/health
```

## 2. Configure ReleaseGuard for `self_hosted` Mode

Open `http://localhost:8200`, create an organisation, project, and API token, then set these in ReleaseGuard's `.env`:

```env
FLAGSMITH_DEPLOYMENT_MODE=self_hosted
FLAGSMITH_SELF_HOSTED_API_URL=http://host.docker.internal:8200/api/v1
FLAGSMITH_SELF_HOSTED_EDGE_API_URL=http://host.docker.internal:8200/api/v1
FLAGSMITH_SELF_HOSTED_UI_BASE_URL=http://localhost:8200
FLAGSMITH_SELF_HOSTED_CLI_API_URL=http://host.docker.internal:8200/api/v1
FLAGSMITH_SELF_HOSTED_MCP_URL=
FLAGSMITH_SELF_HOSTED_ORG_TOKEN=<your-local-org-token>
FLAGSMITH_SELF_HOSTED_PROJECT_ID=<your-local-project-id>
FLAGSMITH_SELF_HOSTED_DEV_ENV_KEY=<your-local-dev-env-key>
```

Cloud credentials (`FLAGSMITH_ORG_TOKEN`, `FLAGSMITH_PROJECT_ID`, etc.) remain untouched and are never overwritten.

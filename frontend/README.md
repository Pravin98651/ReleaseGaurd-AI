# ReleaseGuard AI — Control Plane Frontend

Next.js 16 (App Router) + React 19 + TypeScript + Tailwind CSS 4 + Recharts UI for ReleaseGuard AI.

## Environment Variables

Configure via root `.env` or `frontend/.env.local`:

- `NEXT_PUBLIC_API_BASE_URL` — ReleaseGuard FastAPI URL (default `http://localhost:8000`)
- `NEXT_PUBLIC_DEMO_APP_URL` — NovaShop Demo Frontend URL (default `http://localhost:3001`)
- `NEXT_PUBLIC_FLAGSMITH_UI_BASE_URL` — Flagsmith dashboard base URL for deep links (default `https://app.flagsmith.com`)

## Development & Verification Commands

```bash
npm ci
npm run dev          # Development server on http://localhost:3000
npx next typegen     # Generate typed App Router definitions
npx tsc --noEmit     # Strict TypeScript check
npm run lint         # ESLint 9 check
npx vitest run       # Unit & component tests (Vitest + React Testing Library)
npm run build        # Production Next.js build
```

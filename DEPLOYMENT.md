# ReliefMesh AI v2.0 — Two-Project Vercel & Supabase Deployment Guide

## 1. Vercel Projects (Same GitHub Repository: `BSPrajwal67/ReliefMesh-AI`)

| Setting | Backend Project (`reliefmesh-api`) | Frontend Project (`reliefmesh-web`) |
| :--- | :--- | :--- |
| **Root Directory** | `.` (repository root) | `web` |
| **Framework Preset** | Other | Next.js |
| **Build Command** | *(default)* | `npm run build` |
| **Entry Point / Routing** | `vercel.json` → `api/index.py` (`/api/*`) | Next.js App Router (`/`, `/track`, `/coordinator`, `/coordinator/login`) |
| **Health Check** | `GET /api/health` | `GET /` |

## 2. Environment Variables

| Variable | Project | Visibility | Description |
| :--- | :--- | :--- | :--- |
| `APP_ENV` | `reliefmesh-api` | Config | Set to `production` (disables SQLite fallback). |
| `SUPABASE_URL` | `reliefmesh-api` | Config | Your Supabase Project URL. |
| `SUPABASE_SERVICE_ROLE_KEY` | `reliefmesh-api` | **SECRET** | Backend-only Supabase service role key. Never expose to frontend. |
| `JWT_SECRET` | `reliefmesh-api` | **SECRET** | Strong random secret for signing `HttpOnly` coordinator session cookies. |
| `CSRF_SECRET` | `reliefmesh-api` | **SECRET** | Strong random secret for CSRF protection. |
| `ALLOWED_ORIGINS` | `reliefmesh-api` | Config | Deployed frontend URL (e.g. `https://reliefmesh-web.vercel.app`). |
| `NEXT_PUBLIC_API_BASE_URL` | `reliefmesh-web` | Public | Deployed backend URL (e.g. `https://reliefmesh-api.vercel.app`). Required in production. |

## 3. Same-Origin Proxy, Cookies & CSRF
- Browser requests from `reliefmesh-web` target `/api/*` on the same origin.
- `web/next.config.ts` rewrites `/api/:path*` to `${NEXT_PUBLIC_API_BASE_URL}/api/:path*`.
- `api/index.py` sets `rm_coord_session` as `HttpOnly`, `Secure` (in production), `SameSite=Lax`, and requires `X-CSRF-Token` on mutating coordinator endpoints.

## 4. Supabase Setup
1. Create a Supabase project.
2. Open the **SQL Editor** and run `reliefmesh_ai/schema.sql` (creates tables, RLS policies, and `approve_dispatch_atomic` RPC).
3. In **Authentication → Users**, create your coordinator user (email + password).
4. In **SQL Editor**, assign the coordinator role:
   ```sql
   INSERT INTO users_roles (email, role, organisation)
   VALUES ('your-coordinator@domain.org', 'coordinator', 'Command Center');
   ```
5. Deploy `reliefmesh-api` first, verify `GET /api/health`, then set `NEXT_PUBLIC_API_BASE_URL` on `reliefmesh-web` and deploy.

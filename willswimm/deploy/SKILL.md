---
name: deploy
description: Deploy WillSwim services and manage custom domains — frontend (Vercel), backend API (Fly.io), DNS (Porkbun). Use when the user asks to deploy, ship, push to production, redeploy, or manage domains/DNS.
allowed-tools: Bash(bash *), Bash(curl *), Bash(dig *), Read, Edit, Write
---

Deploy WillSwim services to production.

Credentials are stored in Claude's global settings at `~/.claude/settings.json` under `env`:
- `SUPABASE_DB_PASSWORD` — database password
- `SUPABASE_ACCESS_TOKEN` — Supabase management API token
- `PORKBUN_API_KEY` — Porkbun DNS API key
- `PORKBUN_SECRET_KEY` — Porkbun DNS secret key

## Architecture

| Service | Platform | URL |
|---|---|---|
| Frontend (Next.js 16) | Vercel | https://willswim.io (also: willswim.us, www.willswim.io, www.willswim.us) |
| Backend API (Go/chi) | Fly.io | https://willswim-api.fly.dev |
| Database (Postgres 17) | Supabase Pro | db.ripdmnbhzmzrqtworgud.supabase.co |
| Auth | Supabase Auth | Email OTP (currently) |

## Accounts

- Vercel: daizhixia@gmail.com
- Fly.io: jackwillfly3235@gmail.com (app name: `willswim-api`, region: `iad`)
- Supabase: linked via GitHub (jackwillfly3235), project ref: `ripdmnbhzmzrqtworgud`

## Environment Variables

### Vercel (frontend)
- `NEXT_PUBLIC_SUPABASE_URL` = `https://ripdmnbhzmzrqtworgud.supabase.co`
- `NEXT_PUBLIC_SUPABASE_ANON_KEY` = `sb_publishable_pMSd0wC6Wm02AThhxIM_pg_opQd3qn3`
- `NEXT_PUBLIC_API_URL` = `https://willswim-api.fly.dev/api/v1` (MUST include `/api/v1` — frontend appends paths like `/swimmers/search` directly)
- `NEXT_PUBLIC_SITE_URL` = `https://willswim.io`
- `NEXT_PUBLIC_GA_ID` = `G-RWP3TYKLDY` (Google Analytics 4)

### Fly.io (backend)
- `DATABASE_URL` — set as Fly secret, connects to Supabase Postgres (URL-encode the password when constructing the URL)

### Supabase
- `SUPABASE_ACCESS_TOKEN` — stored in `~/.claude/settings.json` env
- `SUPABASE_DB_PASSWORD` — stored in `~/.claude/settings.json` env

## Commands

### Deploy frontend only

```bash
cd /Users/zhixiadai/work/willswimm/frontend && vercel --yes --prod
```

### Deploy backend only

```bash
cd /Users/zhixiadai/work/willswimm/backend && unset FLY_API_TOKEN && fly deploy
```

### Deploy both

Run frontend and backend deploys sequentially.

### Update Vercel env var

```bash
cd /Users/zhixiadai/work/willswimm/frontend
vercel env rm <VAR_NAME> production --yes
echo "<value>" | vercel env add <VAR_NAME> production
```

After updating env vars, redeploy frontend: `vercel --yes --prod`

### Update Fly secret

```bash
cd /Users/zhixiadai/work/willswimm/backend && unset FLY_API_TOKEN && fly secrets set <KEY>=<value>
```

### Push schema migrations

```bash
cd /Users/zhixiadai/work/willswimm && supabase db push --linked
```

## Verification

1. Backend health: `curl -s https://willswim-api.fly.dev/api/v1/health` → `{"status":"ok"}`
2. Backend data: `curl -s "https://willswim-api.fly.dev/api/v1/swimmers/search?q=will+dai"` → should return Will Dai, SRVA
3. Frontend: `curl -s -o /dev/null -w "%{http_code}" https://willswim.io/` → `200`
4. Reference data: `curl -s https://willswim-api.fly.dev/api/v1/reference/events` → 53 events

## Key Files

- `frontend/src/lib/api.ts` — API client, uses `NEXT_PUBLIC_API_URL` as base
- `frontend/src/lib/supabase.ts` — Supabase browser client
- `frontend/src/lib/AuthContext.tsx` — Auth context with Supabase session
- `backend/cmd/api/main.go` — Go API entry point
- `backend/internal/api/server.go` — Chi router, all API endpoints, CORS (`*`)
- `backend/internal/db/pool.go` — pgx pool using `DATABASE_URL`
- `backend/Dockerfile` — Multi-stage Go build, alpine base
- `backend/fly.toml` — Fly.io config (shared-cpu-1x, 256MB, auto-stop)

## Troubleshooting

- **Fly auth fails**: Always run `unset FLY_API_TOKEN` before any `fly` command. A stale env var overrides the interactive `fly auth login` session token. If still failing, have user run `! fly auth login`.
- **Fly app suspended**: Machines auto-stop when idle. They auto-start on first request — first hit may be slow (~5s cold start).
- **Vercel "not linked"**: Run vercel commands from `/Users/zhixiadai/work/willswimm/frontend` (that's where `.vercel/` is).
- **Vercel env var already exists**: Must `vercel env rm` first, then `vercel env add` — cannot update in-place.
- **Frontend search returns empty**: The search query (`backend/sql/queries/swimmers.sql`) requires the swimmer to have at least one `raw_times` entry. If `raw_times` is empty/partial, search returns no results.
- **Supabase migrations fail on FK**: Migrations referencing events/standard_sets fail if those tables are empty. Earlier migrations populate them, but if DB was reset, seed data must be inserted first.
- **Backend build fails**: Check `go.mod` version matches Dockerfile (`golang:1.26-alpine`).
- **CORS issues**: Backend CORS is set to `*` in `backend/internal/api/server.go`.

## Custom Domains

Primary domain: `willswim.io` (canonical)
Registrar: Porkbun (API keys in Claude global settings: `PORKBUN_API_KEY`, `PORKBUN_SECRET_KEY`)

| Domain | Type | Behavior |
|---|---|---|
| willswim.io | A → 76.76.21.21 | Primary (serves site) |
| www.willswim.io | CNAME → cname.vercel-dns.com | 301 redirect → willswim.io |
| willswim.us | A → 76.76.21.21 | 301 redirect → willswim.io |
| www.willswim.us | CNAME → cname.vercel-dns.com | 301 redirect → willswim.io |

### Porkbun DNS API

Base URL: `https://api.porkbun.com/api/json/v3`

All requests are POST with JSON body containing `apikey` and `secretapikey` from env vars `$PORKBUN_API_KEY` and `$PORKBUN_SECRET_KEY`.

```bash
# List records
curl -s -X POST https://api.porkbun.com/api/json/v3/dns/retrieve/<domain> \
  -H "Content-Type: application/json" \
  -d "{\"apikey\":\"$PORKBUN_API_KEY\",\"secretapikey\":\"$PORKBUN_SECRET_KEY\"}"

# Create record
curl -s -X POST https://api.porkbun.com/api/json/v3/dns/create/<domain> \
  -H "Content-Type: application/json" \
  -d "{\"apikey\":\"$PORKBUN_API_KEY\",\"secretapikey\":\"$PORKBUN_SECRET_KEY\",\"type\":\"A\",\"content\":\"76.76.21.21\",\"name\":\"\",\"ttl\":\"600\"}"

# Delete record
curl -s -X POST https://api.porkbun.com/api/json/v3/dns/delete/<domain>/<record_id> \
  -H "Content-Type: application/json" \
  -d "{\"apikey\":\"$PORKBUN_API_KEY\",\"secretapikey\":\"$PORKBUN_SECRET_KEY\"}"
```

### Verify DNS

```bash
dig willswim.io A +short        # → 76.76.21.21
dig www.willswim.io CNAME +short # → cname.vercel-dns.com
```

## Cost Summary

| Service | Monthly Cost |
|---|---|
| Vercel (frontend) | Free |
| Fly.io (backend) | Free (shared-cpu-1x, 256MB, auto-stop) |
| Supabase Pro (34GB DB) | ~$28 ($25 base + ~$3 storage overage) |
| **Total** | **~$28/mo** |

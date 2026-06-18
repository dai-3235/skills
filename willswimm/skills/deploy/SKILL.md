---
name: willswim-deploy
description: Deploy WillSwim services and manage custom domains — frontend (Fly.io), backend API (Fly.io), DNS (Porkbun). Use when the user asks to deploy, ship, push to production, redeploy, or manage domains/DNS.
allowed-tools: Bash(bash *), Bash(curl *), Bash(dig *), Bash(fly *), Read, Edit, Write
---

Deploy WillSwim services to production.

Credentials are stored in Claude's global settings at `~/.claude/settings.json` under `env`:
- `SUPABASE_DB_PASSWORD` — database password
- `SUPABASE_ACCESS_TOKEN` — Supabase management API token
- `PORKBUN_API_KEY` — Porkbun DNS API key
- `PORKBUN_SECRET_KEY` — Porkbun DNS secret key

> **History:** the frontend was migrated OFF Vercel to Fly.io in June 2026 to cut
> cost (Vercel's per-request / Active-CPU / egress billing on the ~3M-URL crawlable
> catalog). The Vercel project `frontend` has been DELETED. Do NOT use any `vercel`
> commands — they will fail / target nothing.

## Architecture

| Service | Platform | URL |
|---|---|---|
| Frontend (Next.js 16) | Fly.io (app `willswim-web`) | https://willswim.io (also: willswim.us, www.willswim.io, www.willswim.us) |
| Backend API (Go/chi) | Fly.io (app `willswim-api`) | https://willswim-api.fly.dev |
| Database (Postgres 17) | Supabase Pro | db.ripdmnbhzmzrqtworgud.supabase.co |
| Auth | Supabase Auth | Email OTP (currently) |

Both Fly apps live in region `iad`. Frontend is 1GB always-on (no cold starts for
crawlers); backend is 256MB auto-stop.

## Accounts

- Fly.io: jackwillfly3235@gmail.com (apps: `willswim-web` frontend, `willswim-api` backend; region `iad`)
- Supabase: linked via GitHub (jackwillfly3235), project ref: `ripdmnbhzmzrqtworgud`
- Cloudflare: account `eab82d7c1de11054833bfedfed91becf`. `willswim.io` zone id `414455497d47c5f79094be4aeb170112`, nameservers `rocky.ns.cloudflare.com` + `serena.ns.cloudflare.com`. In front of Fly for free CDN/egress. API token + account id in global settings (`CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`); token can edit DNS + cache rules but NOT zone settings or create zones.

## Environment Variables

### Frontend (NEXT_PUBLIC_*) — inlined at BUILD time

These are baked into the client bundle during `fly deploy` via Docker build args
(see `frontend/fly.toml` `[build.args]` and `frontend/Dockerfile` `ARG`s). They are
public by design (embedded in client JS). To change one, edit `frontend/fly.toml`
`[build.args]` (or pass `fly deploy --build-arg KEY=value`) and redeploy.

- `NEXT_PUBLIC_SUPABASE_URL` = `https://ripdmnbhzmzrqtworgud.supabase.co`
- `NEXT_PUBLIC_SUPABASE_ANON_KEY` = legacy anon JWT (`role: anon`, ref `ripdmnbhzmzrqtworgud`)
- `NEXT_PUBLIC_API_URL` = `https://willswim-api.fly.dev/api/v1` (MUST include `/api/v1`)
- `NEXT_PUBLIC_SITE_URL` = `https://willswim.io`
- `NEXT_PUBLIC_GA_ID` = `G-RWP3TYKLDY` (Google Analytics 4)

### Fly.io (backend)
- `DATABASE_URL` — set as Fly secret, connects to Supabase Postgres (URL-encode the password)

### Supabase
- `SUPABASE_ACCESS_TOKEN`, `SUPABASE_DB_PASSWORD` — stored in `~/.claude/settings.json` env

## Commands

### Deploy frontend only

```bash
cd /Users/zhixiadai/work/willswimm/frontend && fly deploy --ha=false
```

Fly builds the Docker image (remote builder), bakes `NEXT_PUBLIC_*` from
`fly.toml [build.args]`, and rolls the single machine. No per-request billing,
no build-minute billing — flat ~$5–7/mo.

> Changing a public env var: edit `frontend/fly.toml [build.args]`, then redeploy.
> The build inlines the new value into the client bundle.

### Deploy backend only

```bash
cd /Users/zhixiadai/work/willswimm/backend && unset FLY_API_TOKEN && fly deploy
```

### Deploy both

Run frontend and backend deploys sequentially.

### Update Fly secret (backend)

```bash
cd /Users/zhixiadai/work/willswimm/backend && unset FLY_API_TOKEN && fly secrets set <KEY>=<value>
```

### Push schema migrations

```bash
cd /Users/zhixiadai/work/willswimm && supabase db push --linked
```

## Verification

1. Backend health: `curl -s https://willswim-api.fly.dev/api/v1/health` → `{"status":"ok"}`
2. Backend data: `curl -s "https://willswim-api.fly.dev/api/v1/swimmers/search?q=will+dai"` → Will Dai, SRVA
3. Frontend: `curl -s -o /dev/null -w "%{http_code}" https://willswim.io/` → `200`
4. Frontend served by Fly (not stale CDN): `curl -sI https://willswim.io/ | grep -i server` → `Fly/...`
5. Reference data: `curl -s https://willswim-api.fly.dev/api/v1/reference/events` → 53 events

## Key Files

- `frontend/Dockerfile` — multi-stage Node 24 build; `output: "standalone"`; NEXT_PUBLIC via build args
- `frontend/fly.toml` — Fly config for `willswim-web` (1GB, always-on, `[build.args]` for public env)
- `frontend/next.config.ts` — `output: "standalone"`; host-matched willswim.us → willswim.io redirect
- `frontend/src/lib/api.ts` — API client, uses `NEXT_PUBLIC_API_URL` as base
- `frontend/src/lib/supabase.ts` — Supabase browser client
- `backend/cmd/api/main.go` — Go API entry point
- `backend/internal/api/server.go` — Chi router, all endpoints, CORS (`*`)
- `backend/Dockerfile`, `backend/fly.toml` — backend Fly config (shared-cpu-1x, 256MB, auto-stop)

## Troubleshooting

- **Fly auth fails**: Always run `unset FLY_API_TOKEN` before any `fly` command. A stale env var overrides the interactive `fly auth login` session token. If still failing, have user run `! fly auth login`.
- **Frontend cold/slow**: `willswim-web` is always-on (`min_machines_running = 1`); it should not cold-start. If it does, check `fly scale show -a willswim-web`.
- **NEXT_PUBLIC_* baked empty / `createClient("","")` throws**: a build arg in `fly.toml [build.args]` is empty. Fill the real (public) value and redeploy.
- **Frontend search returns empty**: search query requires the swimmer to have ≥1 `raw_times` entry.
- **Supabase migrations fail on FK**: migrations referencing events/standard_sets fail if those tables are empty; seed first.
- **Backend build fails**: check `go.mod` version matches Dockerfile (`golang:1.26-alpine`).
- **CORS issues**: backend CORS is `*` in `backend/internal/api/server.go`.
- **sitemap index under-reports shards**: pre-existing `sitemap_swimmers_count` RPC timeout (57014); optimize that RPC separately.

## Custom Domains

Primary domain: `willswim.io` (canonical). Registrar/DNS: Porkbun (API keys in
global settings: `PORKBUN_API_KEY`, `PORKBUN_SECRET_KEY`).

Fly app `willswim-web` IPs: IPv4 `66.241.125.209` (shared), IPv6 `2a09:8280:1::12d:f31f:0`.

| Domain | DNS (at Porkbun) | Behavior |
|---|---|---|
| willswim.io | A → 66.241.125.209, AAAA → 2a09:8280:1::12d:f31f:0 | Primary (serves site) |
| www.willswim.io | CNAME → willswim-web.fly.dev | served by Fly |
| willswim.us | A → 66.241.125.209, AAAA → … | 308 redirect → willswim.io (host redirect in next.config.ts) |
| www.willswim.us | CNAME → willswim-web.fly.dev | 308 redirect → willswim.io |

Fly TLS certs are issued for all four hostnames (`fly certs list -a willswim-web`).
Google site-verification TXT + NS records on both domains are preserved — do not remove.

### Cloudflare (in front of Fly, free plan)

`willswim.io` is on Cloudflare (zone `414455497d47c5f79094be4aeb170112`). Nameservers
at Porkbun point to `rocky.ns.cloudflare.com` + `serena.ns.cloudflare.com`. DNS records
(apex A/AAAA, www CNAME — all 🟧 proxied — + Google TXT) live in Cloudflare. SSL mode
is `full` (works with Fly's cert; `full (strict)` is an optional dashboard tweak — the
API token can't change zone settings). A cache rule in the `http_request_cache_settings`
phase makes `willswim.io`/`www` cache-eligible and respects origin Cache-Control
(so Next ISR/`s-maxage` headers drive edge TTL → free egress, crawl absorbed at edge).

`willswim.us` is NOT on Cloudflare — still Porkbun DNS → Fly direct (redirect happens
at the Fly origin). Add it as a second CF zone later if desired (optional).

Cloudflare API (token in `$CLOUDFLARE_API_TOKEN`, account `$CLOUDFLARE_ACCOUNT_ID`):
```bash
# list zones / records
curl -s "https://api.cloudflare.com/client/v4/zones?name=willswim.io" -H "Authorization: Bearer $CLOUDFLARE_API_TOKEN"
curl -s "https://api.cloudflare.com/client/v4/zones/414455497d47c5f79094be4aeb170112/dns_records" -H "Authorization: Bearer $CLOUDFLARE_API_TOKEN"
# purge edge cache after a deploy if needed
curl -s -X POST "https://api.cloudflare.com/client/v4/zones/414455497d47c5f79094be4aeb170112/purge_cache" -H "Authorization: Bearer $CLOUDFLARE_API_TOKEN" -H "Content-Type: application/json" -d '{"purge_everything":true}'
```
Token CANNOT: change zone settings (SSL mode, Always Use HTTPS) or create zones —
do those in the dashboard.

### Porkbun DNS API

Base URL: `https://api.porkbun.com/api/json/v3`. All requests POST with JSON body
containing `apikey` / `secretapikey` from `$PORKBUN_API_KEY` / `$PORKBUN_SECRET_KEY`.

```bash
# List records
curl -s -X POST https://api.porkbun.com/api/json/v3/dns/retrieve/<domain> \
  -H "Content-Type: application/json" \
  -d "{\"apikey\":\"$PORKBUN_API_KEY\",\"secretapikey\":\"$PORKBUN_SECRET_KEY\"}"

# Edit record (by id)
curl -s -X POST https://api.porkbun.com/api/json/v3/dns/edit/<domain>/<record_id> \
  -H "Content-Type: application/json" \
  -d "{\"apikey\":\"$PORKBUN_API_KEY\",\"secretapikey\":\"$PORKBUN_SECRET_KEY\",\"type\":\"A\",\"content\":\"66.241.125.209\",\"name\":\"\",\"ttl\":\"600\"}"
```

### Verify DNS

```bash
dig willswim.io A +short          # → 66.241.125.209
dig www.willswim.io CNAME +short  # → willswim-web.fly.dev
```

## Cost Summary

| Service | Monthly Cost |
|---|---|
| Fly.io frontend (`willswim-web`, 1GB always-on) | ~$5–7 flat (no per-request/egress billing) |
| Fly.io backend (`willswim-api`, 256MB auto-stop) | ~Free |
| Supabase Pro (34GB DB) | ~$28 ($25 base + ~$3 storage overage) |

Cost is flat regardless of crawl volume because Fly bills by machine size, not
requests/egress. Adding Cloudflare in front makes egress free and absorbs the
crawl at the edge (origin only handles cache misses).

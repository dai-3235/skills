---
name: willswim-analytics
description: Manage WillSwim website analytics (Google Analytics 4, ad pixels). Use when the user asks about analytics, tracking, conversions, ad pixels, or page view data.
allowed-tools: Bash(bash *), Bash(curl *), Read, Edit, Write
---

Manage WillSwim website analytics and tracking setup.

## Current Setup

| Tool | ID | Purpose |
|------|-----|---------|
| Google Analytics 4 | `G-RWP3TYKLDY` | User behavior, traffic sources, conversions, ad attribution |

## Architecture

- **Component**: `frontend/src/components/GoogleAnalytics.tsx` — Client component using `next/script`
- **Env var**: `NEXT_PUBLIC_GA_ID` — set in `.env.local` and Vercel production env
- **Strategy**: `afterInteractive` — loads after hydration, does not block rendering

## Accounts

- GA4 property owner: daizhixia@gmail.com
- GA4 dashboard: https://analytics.google.com/ (property for willswim.io)

## Environment Variables

### Vercel (production)
- `NEXT_PUBLIC_GA_ID` = `G-RWP3TYKLDY`

### Local development
- Set in `frontend/.env.local`
- Remove or leave empty to disable tracking in dev

## Adding New Tracking Pixels

To add a new ad pixel (Meta, TikTok, etc.):

1. Create a new client component in `frontend/src/components/` (e.g., `MetaPixel.tsx`)
2. Use `next/script` with `strategy="afterInteractive"`
3. Import and add to `frontend/src/app/layout.tsx` inside `<body>`
4. Add the pixel ID as `NEXT_PUBLIC_<PLATFORM>_PIXEL_ID` env var
5. Set the env var in Vercel: `vercel env add NEXT_PUBLIC_<PLATFORM>_PIXEL_ID production`
6. Redeploy: `cd frontend && vercel --yes --prod`

## Custom Events

To track custom events (e.g., swimmer search, sign-up):

```typescript
// Call from any client component
window.gtag?.('event', 'search', {
  search_term: query,
});

window.gtag?.('event', 'sign_up', {
  method: 'email_otp',
});
```

## Conversions for Google Ads

1. Go to GA4 → Admin → Events → mark event as conversion
2. Link GA4 to Google Ads in GA4 → Admin → Google Ads Links
3. Import conversions in Google Ads → Tools → Conversions → Import from GA4

## Verification

```bash
# Check GA script loads on production
curl -s https://willswim.io | grep -o "googletagmanager.com/gtag/js?id=G-[A-Z0-9]*"

# Check in GA4 dashboard: Realtime → visit willswim.io and confirm hit appears
```

## Key Files

- `frontend/src/components/GoogleAnalytics.tsx` — GA4 script loader
- `frontend/src/app/layout.tsx` — Root layout (where analytics component is mounted)
- `frontend/.env.local` — Local env with GA ID

---
name: nextjs-seo
description: SEO for Next.js App Router — metadata API, JSON-LD structured data, sitemaps, robots, and domain-specific schema.org patterns for swimming data
---

# SEO & Structured Data

## Next.js Metadata API

### Static Metadata (layout or page)

```tsx
// app/layout.tsx
import type { Metadata } from 'next';

export const metadata: Metadata = {
  metadataBase: new URL('https://willswimm.com'),
  title: {
    default: 'WillSwimm — Swim Times & Rankings',
    template: '%s | WillSwimm',
  },
  description: 'Track swim times, personal bests, rankings, and meet results for USA Swimming athletes.',
  openGraph: {
    type: 'website',
    locale: 'en_US',
    siteName: 'WillSwimm',
  },
  twitter: {
    card: 'summary_large_image',
  },
  robots: {
    index: true,
    follow: true,
  },
};
```

### Dynamic Metadata (per page)

```tsx
// app/swimmer/[id]/[slug]/page.tsx
import type { Metadata } from 'next';

export async function generateMetadata({
  params,
}: {
  params: Promise<{ id: string; slug: string }>;
}): Promise<Metadata> {
  const { id } = await params;
  const swimmer = await getSwimmer(id);

  return {
    title: `${swimmer.full_name} — Swim Times & Rankings`,
    description: `${swimmer.full_name}, age ${swimmer.age}, ${swimmer.club_name} (${swimmer.lsc_code}). Personal bests, meet results, and national rankings.`,
    openGraph: {
      title: `${swimmer.full_name} | WillSwimm`,
      description: `View ${swimmer.full_name}'s swim times and rankings`,
      type: 'profile',
    },
    alternates: {
      canonical: `/swimmer/${id}/${slug}`,
    },
  };
}
```

### Metadata Inheritance

Metadata merges from parent layout to child page:
- `title.template` in layout applies to child page titles
- Child metadata overrides parent for the same fields
- `metadataBase` set once in root layout, inherited everywhere

## JSON-LD Structured Data

### Swimmer Profile → schema.org/Person + Athlete

```tsx
// app/swimmer/[id]/[slug]/page.tsx
function SwimmerJsonLd({ swimmer, bests }: { swimmer: Swimmer; bests: PersonalBest[] }) {
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'Person',
    name: swimmer.full_name,
    gender: swimmer.gender === 'M' ? 'Male' : 'Female',
    birthPlace: swimmer.hometown_city && swimmer.hometown_state
      ? { '@type': 'Place', name: `${swimmer.hometown_city}, ${swimmer.hometown_state}` }
      : undefined,
    memberOf: {
      '@type': 'SportsTeam',
      name: swimmer.club_name,
      identifier: swimmer.club_code,
    },
    url: `https://willswimm.com/swimmer/${swimmer.person_key}/${slugify(swimmer.full_name)}`,
  };

  return (
    <script
      type="application/ld+json"
      dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
    />
  );
}
```

### Meet → schema.org/SportsEvent

```tsx
function MeetJsonLd({ meet }: { meet: Meet }) {
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'SportsEvent',
    name: meet.meet_name,
    startDate: meet.start_date,
    endDate: meet.end_date,
    sport: 'Swimming',
    organizer: {
      '@type': 'Organization',
      name: meet.host_club_name,
    },
    location: {
      '@type': 'Place',
      name: meet.lsc_code,
    },
  };

  return (
    <script
      type="application/ld+json"
      dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
    />
  );
}
```

### BreadcrumbList

```tsx
function BreadcrumbJsonLd({ items }: { items: { name: string; url: string }[] }) {
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'BreadcrumbList',
    itemListElement: items.map((item, i) => ({
      '@type': 'ListItem',
      position: i + 1,
      name: item.name,
      item: `https://willswimm.com${item.url}`,
    })),
  };

  return (
    <script
      type="application/ld+json"
      dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
    />
  );
}
```

### Organization (site-wide, in root layout)

```tsx
function OrganizationJsonLd() {
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'Organization',
    name: 'WillSwimm',
    url: 'https://willswimm.com',
    description: 'Swim times, rankings, and analytics for USA Swimming athletes',
  };

  return (
    <script
      type="application/ld+json"
      dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
    />
  );
}
```

## Sitemap

```tsx
// app/sitemap.ts
import type { MetadataRoute } from 'next';

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const baseUrl = 'https://willswimm.com';

  const staticPages = [
    { url: baseUrl, lastModified: new Date(), priority: 1.0 },
    { url: `${baseUrl}/clubs`, lastModified: new Date(), priority: 0.8 },
  ];

  // Dynamic swimmer pages (top swimmers by ranking)
  const swimmers = await getTopSwimmers(1000);
  const swimmerPages = swimmers.map((s) => ({
    url: `${baseUrl}/swimmer/${s.person_key}/${slugify(s.full_name)}`,
    lastModified: new Date(),
    changeFrequency: 'weekly' as const,
    priority: 0.7,
  }));

  // Dynamic meet pages
  const meets = await getRecentMeets(500);
  const meetPages = meets.map((m) => ({
    url: `${baseUrl}/meets/${m.meet_key}/${slugify(m.meet_name)}`,
    lastModified: new Date(m.end_date),
    changeFrequency: 'monthly' as const,
    priority: 0.6,
  }));

  return [...staticPages, ...swimmerPages, ...meetPages];
}
```

## Robots

```tsx
// app/robots.ts
import type { MetadataRoute } from 'next';

export default function robots(): MetadataRoute.Robots {
  return {
    rules: [
      {
        userAgent: '*',
        allow: '/',
        disallow: ['/api/', '/login', '/profile'],
      },
    ],
    sitemap: 'https://willswimm.com/sitemap.xml',
  };
}
```

## SEO Standards

- Title: max 60 characters, unique per page
- Description: max 160 characters, unique per page
- Canonical URL on every page (via `alternates.canonical`)
- One H1 per page, matches the title intent
- Structured data validates at https://validator.schema.org/
- Server-rendered content for all crawlable pages (no client-only rendering)
- LCP < 2.5s on 4G mobile connection

## HTML Template Reuse Patterns

### Shared Page Template for Swimmer Sub-pages

```tsx
// components/templates/SwimmerPageTemplate.tsx
interface SwimmerPageTemplateProps {
  swimmer: Swimmer;
  title: string;
  breadcrumbs: { name: string; url: string }[];
  children: React.ReactNode;
}

export function SwimmerPageTemplate({ swimmer, title, breadcrumbs, children }: SwimmerPageTemplateProps) {
  return (
    <>
      <BreadcrumbJsonLd items={breadcrumbs} />
      <SwimmerJsonLd swimmer={swimmer} />
      <nav aria-label="Breadcrumb">
        {breadcrumbs.map((b, i) => (
          <span key={b.url}>
            {i > 0 && ' / '}
            <a href={b.url}>{b.name}</a>
          </span>
        ))}
      </nav>
      <header>
        <h1>{title}</h1>
        <p>{swimmer.club_name} ({swimmer.lsc_code}) &middot; Age {swimmer.age}</p>
      </header>
      <main>{children}</main>
    </>
  );
}
```

### Shared Layout for Route Groups

```tsx
// app/swimmer/[id]/[slug]/layout.tsx
export default async function SwimmerLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ id: string; slug: string }>;
}) {
  const { id } = await params;
  const swimmer = await getSwimmer(id);

  return (
    <div>
      <SwimmerHeader swimmer={swimmer} />
      <SwimmerNav swimmerId={id} />
      {children}
    </div>
  );
}
```

### Reusable Data Table Template

```tsx
// components/templates/DataTableTemplate.tsx
interface Column<T> {
  key: keyof T;
  header: string;
  render?: (value: T[keyof T], row: T) => React.ReactNode;
}

interface DataTableTemplateProps<T> {
  data: T[];
  columns: Column<T>[];
  emptyMessage?: string;
}

export function DataTableTemplate<T>({ data, columns, emptyMessage }: DataTableTemplateProps<T>) {
  if (data.length === 0) return <p>{emptyMessage ?? 'No data available.'}</p>;

  return (
    <table>
      <thead>
        <tr>
          {columns.map(col => <th key={String(col.key)}>{col.header}</th>)}
        </tr>
      </thead>
      <tbody>
        {data.map((row, i) => (
          <tr key={i}>
            {columns.map(col => (
              <td key={String(col.key)}>
                {col.render ? col.render(row[col.key], row) : String(row[col.key] ?? '')}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
```

## Checklist

- [ ] `generateMetadata()` on every page with unique title + description
- [ ] `metadataBase` set in root layout
- [ ] JSON-LD for swimmers (Person), meets (SportsEvent), breadcrumbs
- [ ] `sitemap.ts` generates dynamic entries for top swimmers and recent meets
- [ ] `robots.ts` disallows private routes
- [ ] Canonical URLs set via `alternates.canonical`
- [ ] All above-the-fold content server-rendered (no hydration-dependent text)
- [ ] Validate structured data with schema.org validator before shipping

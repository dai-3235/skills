---
name: willswim-db-migrate
description: Migrate data between local and hosted Supabase databases — export/import tables, handle large bulk loads. Use when the user asks to migrate data, sync databases, or move data to production.
allowed-tools: Bash(bash *), Read, Edit, Write
---

Migrate data between local and hosted Supabase Postgres databases.

Credentials are stored in Claude's global settings at `~/.claude/settings.json` under `env`:
- `SUPABASE_DB_PASSWORD` — used in production connection strings below as `$SUPABASE_DB_PASSWORD`

## Databases

| Environment | Connection | Size | Plan |
|---|---|---|---|
| Local | `postgresql://postgres:postgres@127.0.0.1:54322/postgres` | ~41 GB | Local (free) |
| Production | `postgresql://postgres:$SUPABASE_DB_PASSWORD@db.ripdmnbhzmzrqtworgud.supabase.co:5432/postgres` | ~34 GB | Pro ($25/mo + $0.125/GB overage) |

## Production Data (as of 2026-05-25)

| Table | Rows | Status |
|---|---|---|
| raw_times | 90,673,254 | Loaded |
| personal_bests | 11,526,161 | Loaded |
| persons | 3,288,804 | Loaded |
| raw_persons | 3,288,811 | Loaded |
| raw_meets | 84,645 | Loaded |
| raw_clubs | 10,596 | Loaded |
| clubs | 8,207 | Loaded |
| standards | 3,802 | Loaded |
| swim_stats | 500 | Loaded |
| swims | 500 | Loaded |
| meets | 101 | Loaded |
| lscs | 66 | Loaded |
| events | 53 | Loaded |
| standard_sets | 15 | Loaded |
| sources | 2 | Loaded |

## Method: psql \COPY with CSV (REQUIRED)

**DO NOT use pg_dump/pg_restore** — the local pg_dump is v14 and remote is Postgres v17, causing version mismatch errors.

### Export from local

```bash
psql "postgresql://postgres:postgres@127.0.0.1:54322/postgres" \
  -c "\COPY <table> TO '/tmp/<table>.csv' CSV HEADER"
```

If columns differ between local and remote (e.g., `personal_bests` has extra `refreshed_at`):
```bash
psql "postgresql://postgres:postgres@127.0.0.1:54322/postgres" \
  -c "\COPY (SELECT col1,col2,... FROM <table>) TO '/tmp/<table>.csv' CSV HEADER"
```

### Import to production — small tables (<100K rows)

```bash
PGPASSWORD="$SUPABASE_DB_PASSWORD" psql "postgresql://postgres@db.ripdmnbhzmzrqtworgud.supabase.co:5432/postgres" \
  -c "SET statement_timeout = '0';" -c "\COPY <table> FROM '/tmp/<table>.csv' CSV HEADER"
```

### Import to production — large tables (>100K rows)

Supabase Pro auto-scales disk but cannot keep up with a single huge COPY. Split into chunks:

```bash
# 1. Split CSV (omit header row, then re-add to each chunk)
head -1 /tmp/<table>.csv > /tmp/<table>_header.csv
tail -n +2 /tmp/<table>.csv | split -l <CHUNK_SIZE> - /tmp/<table>_chunk_
for f in /tmp/<table>_chunk_*; do
  cat /tmp/<table>_header.csv "$f" > "${f}_h.csv"
done

# 2. Import chunks with pauses for auto-scaling
export PGPASSWORD="$SUPABASE_DB_PASSWORD"
CONN="postgresql://postgres@db.ripdmnbhzmzrqtworgud.supabase.co:5432/postgres"
for f in /tmp/<table>_chunk_*_h.csv; do
  psql "$CONN" -c "SET statement_timeout = '0';" -c "\COPY <table> FROM '$f' CSV HEADER"
  sleep 5
done
```

Recommended chunk sizes:
- persons, raw_persons (3.3M): 300K rows per chunk
- personal_bests (11.5M): 500K rows per chunk
- raw_times (90.7M): 1M rows per chunk

### Speed optimization: drop indexes before large imports

For tables with many indexes (like raw_times with 7 indexes), importing is dramatically faster without secondary indexes. With all indexes: ~18 min/chunk. Without: ~3-4 min/chunk.

```bash
# 1. Save index definitions
PGPASSWORD='z6&GUSex-w6RVKQ' psql "$CONN" -c \
  "SELECT indexdef FROM pg_indexes WHERE tablename = '<table>' AND indexname != '<table>_pkey';"

# 2. Drop non-PK indexes
DROP INDEX IF EXISTS <index_name>;

# 3. Run chunked import (much faster)

# 4. Recreate indexes after import
PGPASSWORD='z6&GUSex-w6RVKQ' psql "$CONN" -c "SET statement_timeout = '0';" -c "
CREATE INDEX <index_name> ON <table> USING btree (...);
"
```

raw_times indexes (for reference):
- `idx_raw_times_swimmer_date` — btree (person_key, calendar_date DESC)
- `idx_raw_times_swimmer_event` — btree (person_key, event_code, course_code, calendar_date DESC)
- `raw_times_calendar_date_idx` — btree (calendar_date)
- `raw_times_lsc_code_idx` — btree (lsc_code)
- `raw_times_meet_key_idx` — btree (meet_key)
- `raw_times_person_key_idx` — btree (person_key)
- `raw_times_pkey` — UNIQUE btree (swim_time_key) — DO NOT DROP

### Resuming a failed/stopped import

If an import stops partway, check how many chunks completed:
```bash
PGPASSWORD='z6&GUSex-w6RVKQ' psql "$CONN" -c "SELECT count(*) FROM <table>;"
```
Then skip already-imported chunks in the import loop (each chunk = CHUNK_SIZE rows).

## Migration Order

Respect foreign key constraints:
1. `lscs`, `sources` (reference data, no deps)
2. `clubs` (depends on lscs)
3. `events`, `standard_sets` (created by migrations)
4. `standards` (depends on events + standard_sets)
5. `raw_clubs`, `raw_meets` (no FK deps)
6. `persons`, `raw_persons` (no FK deps)
7. `personal_bests` (FK → persons)
8. `raw_times` (FK → persons via person_key, do last — largest table)

## Post-Migration

After all data is loaded:

### Reset sequences
```sql
SELECT setval(pg_get_serial_sequence('persons', 'person_key'), (SELECT MAX(person_key) FROM persons));
SELECT setval(pg_get_serial_sequence('events', 'id'), (SELECT MAX(id) FROM events));
SELECT setval(pg_get_serial_sequence('standard_sets', 'id'), (SELECT MAX(id) FROM standard_sets));
```

### Refresh materialized views
Use separate `-c` flags (not semicolons in one string):
```bash
PGPASSWORD='z6&GUSex-w6RVKQ' psql "$CONN" \
  -c "SET statement_timeout = '0';" \
  -c "REFRESH MATERIALIZED VIEW club_activity_yearly;"
```
This may fail with "No space left on device" if the DB is near the auto-scaled disk limit. Wait 10-30 minutes for auto-scaling to provision more disk, then retry.

### Verify search works
```bash
curl -s "https://willswim-api.fly.dev/api/v1/swimmers/search?q=will+dai"
```
Should return Will Dai (person_key 3910693, SRVA, PC).

## Critical Gotchas

- **Statement timeout**: Supabase enforces a default statement timeout. ALWAYS use `SET statement_timeout = '0'` before bulk imports or index creation.
- **Disk auto-scaling**: Single large COPY can fill disk before auto-scaling reacts, crashing Postgres. Always chunk large imports. After a crash, wait 2-5 minutes for DB to restart and disk to expand.
- **Drop indexes for speed**: Secondary indexes on large tables (raw_times) slow COPY from ~3 min to ~18 min per 1M-row chunk. Drop non-PK indexes before import, recreate after.
- **Column mismatches**: Local tables may have columns that remote doesn't (e.g., `personal_bests.refreshed_at`). Always compare schemas before exporting: `\d <table>` on both local and remote.
- **pg_dump version**: Local is v14, remote is v17. pg_dump/pg_restore will fail. Use \COPY CSV only.
- **Seed data before migrations**: Migrations referencing events/standard_sets fail if those tables are empty. Earlier migrations populate them, but if the DB was fully reset, insert seed data first.
- **COPY transactions are atomic**: A failed COPY rolls back completely — no partial data left behind. Safe to retry.
- **Materialized view refresh needs disk headroom**: The `REFRESH MATERIALIZED VIEW` command creates a temporary copy. If disk is near capacity, it fails. Wait for auto-scaling.

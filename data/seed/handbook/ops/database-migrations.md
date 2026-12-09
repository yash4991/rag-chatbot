---
doc_id: HB-024
title: Database Migrations
department: Engineering
acl_groups: [engineering]
updated_at: 2025-12-08
owner: SRE
---
# Database Migrations

## Tools

| Service | Language | Migration tool |
| --- | --- | --- |
| orders-service | Go | goose |
| payments-service | Kotlin | Flyway |
| inventory-service | Python | Alembic |

Migrations run automatically as a pre-deploy step in the pipeline. Never run them by hand in production.

## Expand and contract

Every schema change must keep the **previous** application version working, so that rollbacks are safe. Split breaking changes into steps across separate deploys:

1. **Expand:** add the new column or table (nullable or with a default).
2. **Migrate:** deploy code that writes to both old and new, and backfill existing rows in batches.
3. **Switch:** deploy code that reads from the new column.
4. **Contract:** remove the old column in a later deploy, at least 7 days after the switch.

## Rules for safe migrations

- A migration must not hold a lock for more than **5 seconds**. Set `lock_timeout = '5s'` in Postgres migrations.
- Create indexes with `CREATE INDEX CONCURRENTLY`.
- Backfills run as background jobs in batches of at most 10,000 rows, not inside the migration.
- Adding a `NOT NULL` column to a large table requires a default value.
- Every migration is reviewed by someone from the owning team and tested against a copy of staging data.

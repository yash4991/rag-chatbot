---
doc_id: HB-023
title: Rollback Runbook
department: Engineering
acl_groups: [engineering]
updated_at: 2026-02-13
owner: Release Engineering
---
# Rollback Runbook

When a deploy causes errors, **roll back first, investigate second**. Rolling back is always safe for application code.

## Roll back a service

```bash
qf rollback <service> --env production
```

This re-deploys the previous stable image to 100% of traffic immediately, skipping the canary. It takes about **2 minutes**.

To roll back to a specific version:

```bash
qf rollback <service> --env production --to <commit-sha>
```

## When rollback is not enough

- **Database migrations:** application rollback does not undo migrations. Because migrations follow the expand/contract pattern (see [Database migrations](database-migrations.md)), the previous version still works with the new schema. Never run a down-migration in production without a second engineer and the service owner.
- **Events already published:** consumers must handle events produced by the bad version. Check the dead-letter topics.
- **Feature flags:** if the problem is behind a flag, switching the flag off is faster than a rollback.

## After rolling back

1. Post in the incident channel or #deploys that you rolled back and why.
2. Block the bad commit: `qf deploy block <service> --sha <commit-sha>`.
3. Open a ticket with the error details and link the Grafana dashboard.

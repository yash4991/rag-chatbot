---
doc_id: HB-005
title: Storefront Service
department: Engineering
acl_groups: [engineering]
updated_at: 2025-12-04
owner: Web Experience Team
---
# Storefront Service

The storefront is the customer-facing web shop, built with Angular and server-side rendering.

- **Repository:** `quillfield/storefront`
- **Owner:** Web Experience Team (#team-web)
- **On-call rotation:** web-primary

## Performance budgets

The storefront is checked against these budgets in CI on every pull request. A pull request that breaks a budget cannot merge without an approval from the Web Experience tech lead.

| Metric | Budget |
| --- | --- |
| Largest Contentful Paint (mobile, p75) | 2.5 s |
| Interaction to Next Paint (p75) | 200 ms |
| Initial JavaScript bundle | 250 KB compressed |

## Feature flags

New pages and checkout changes ship behind flags in Flagship (see [Feature flags](../practices/feature-flags.md)).

## Local development

```bash
qf dev up storefront
```

The storefront runs on `http://localhost:4200` and calls a local auth-gateway. Set `USE_STAGING_API=true` to call the staging APIs instead.

---
doc_id: HB-016
title: Branching and Releases
department: Engineering
acl_groups: [engineering]
updated_at: 2026-01-07
owner: Release Engineering
---
# Branching and Releases

## Trunk-based development

- `main` is always deployable.
- Create short-lived branches named `<ticket>-<short-description>`, for example `CHK-412-fix-tax-rounding`.
- Branches should live less than 2 days. Unfinished features are merged behind a feature flag.

## Release schedule

Services deploy continuously: every merge to `main` goes to staging automatically and to production after staging checks pass. The **storefront** and **mobile apps** use a weekly release train that ships every **Tuesday at 10:00 UTC**.

## Change freezes

| Freeze | Dates | Rule |
| --- | --- | --- |
| Holiday peak freeze | 15 December to 5 January | Only fixes for SEV1/SEV2 incidents, approved by the VP of Engineering |
| Black Friday freeze | Wednesday before Black Friday to the following Tuesday | Only incident fixes, approved by the on-call engineering manager |

During freezes, at least half of each team must be available (see the Leave Policy).

## Hotfixes

For a production incident, branch from `main`, get one approval (two for payments-service and auth-gateway), and deploy with `qf deploy --hotfix`. Hotfixes skip the 30-minute staging soak but not the tests.

## Versioning

Libraries use semantic versioning. Services are identified by the Git commit SHA; release notes are generated from merged pull request titles.

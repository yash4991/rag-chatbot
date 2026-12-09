---
doc_id: HB-022
title: Deploy Runbook
department: Engineering
acl_groups: [engineering]
updated_at: 2026-02-13
owner: Release Engineering
---
# Deploy Runbook

Deploys are automated. This page explains what happens and what to do when something goes wrong.

## Pipeline

1. Merge to `main` triggers the CI pipeline: build, tests, image scan.
2. The image is deployed to **staging** by Argo CD.
3. Staging runs end-to-end tests and a **30-minute soak** while alerts are watched.
4. Production deploys as a **canary**: 10% of traffic for 15 minutes, then 50% for 15 minutes, then 100%.
5. The canary is rolled back automatically if the error rate rises by more than 1 percentage point or p95 latency rises by more than 20% compared with the stable version.

## Manual deploys

```bash
qf deploy <service> --env production --sha <commit>
```

Manual deploys are only for re-deploying a known good commit. They still run the canary steps.

## Deploy windows

Production deploys run Monday to Thursday, 08:00 to 17:00 UTC. Friday deploys need approval from the on-call engineering manager. No deploys during change freezes (see [Branching and releases](../practices/branching-and-releases.md)).

## Checking a deploy

- `qf deploy status <service>` shows the current canary step.
- The **Deploys** dashboard in Grafana compares error rates for stable and canary versions.
- Deploy notifications are posted in #deploys.

If a deploy looks wrong, roll back first and investigate later: see the [Rollback runbook](rollback-runbook.md).

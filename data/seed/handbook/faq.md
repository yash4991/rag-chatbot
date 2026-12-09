---
doc_id: HB-030
title: Engineering FAQ
department: Engineering
acl_groups: [engineering]
updated_at: 2026-03-16
owner: Engineering Enablement
---
# Engineering FAQ

## How do I get access to production?

Use just-in-time elevation: `qf access request prod --role operator --reason "..."`. The on-call lead approves it and it lasts 4 hours. See [Accounts and access](onboarding/accounts-and-access.md).

## Can I deploy on a Friday?

Only with approval from the on-call engineering manager. Normal deploy windows are Monday to Thursday, 08:00 to 17:00 UTC.

## A customer reports error QF-PAY-2009. What does it mean?

The same `Idempotency-Key` was reused with a different request body. The client should generate a new key for each new payment. See [Error codes](api/error-codes.md).

## How long do I have to fix a critical vulnerability?

7 days from when the scanner reports it.

## Where should I put a new secret?

In Vault, never in Git or environment files committed to a repository. See [Secrets management](security/secrets-management.md).

## How many approvals does my pull request need?

One for most repositories; two for auth-gateway, payments-service and infrastructure.

## Who do I ask about the qf tool?

#dev-experience.

## How do I learn which team owns a service?

Every repository has an `OWNERS` file and the service catalogue in the developer portal lists the owning team and its on-call rotation.

## What is the error budget for a 99.9% SLO?

About 43 minutes of downtime per month.

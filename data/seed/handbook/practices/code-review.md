---
doc_id: HB-015
title: Code Review Guidelines
department: Engineering
acl_groups: [engineering]
updated_at: 2026-02-09
owner: Engineering Enablement
---
# Code Review Guidelines

Every change to production code is reviewed by at least one other engineer.

## Approvals

| Repository | Approvals needed |
| --- | --- |
| Most repositories | 1 |
| auth-gateway | 2 (one from the Identity Team) |
| payments-service | 2 (one from the Payments Team) |
| infrastructure (Terraform) | 2 (one from SRE) |

## For authors

- Keep pull requests small: aim for **under 400 changed lines**. Split larger work into a stack of pull requests.
- Write a description: what changed, why, how it was tested, and screenshots for UI changes.
- CI must be green before asking for review.
- Do not merge your own pull request without the required approvals, even in an emergency; use the incident hotfix process instead.

## For reviewers

- Respond within **1 business day**. If you can't, say so and suggest another reviewer.
- Prefix optional comments with `nit:` so the author knows they are not blocking.
- Check tests, error handling, logging (no personal data in logs) and backwards compatibility of APIs and events.
- Approve when the change is good enough, not perfect.

## Automated checks

CI runs linting, unit tests, the API linter, dependency scanning and gitleaks secret scanning. CODEOWNERS files assign reviewers automatically.

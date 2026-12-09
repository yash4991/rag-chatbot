---
doc_id: HB-019
title: Feature Flags
department: Engineering
acl_groups: [engineering]
updated_at: 2025-11-18
owner: Developer Experience
---
# Feature Flags

We use **Flagship**, our internal feature-flag service, to ship code before it is switched on.

## Types of flags

| Type | Purpose | Maximum lifetime |
| --- | --- | --- |
| Release | Hide unfinished features | 30 days after reaching 100% |
| Experiment | A/B tests | Until the experiment ends (max 90 days) |
| Ops | Kill switches for risky dependencies | Permanent, reviewed yearly |
| Permission | Features for specific merchants or plans | Permanent |

## Rolling out

1. Create the flag with `qf flags create <name> --type release --owner <team>`.
2. Turn it on for internal users, then 1%, 10%, 50% and 100% of traffic.
3. Watch error rates and latency on the service dashboard at each step for at least 30 minutes.
4. Remove the flag and the old code path within **30 days** of reaching 100%.

Flags past their lifetime are reported weekly to the owning team in #eng-flag-debt.

## Rules

- Flag names use kebab-case and start with the team name: `checkout-new-tax-engine`.
- Flags must default to **off** if Flagship is unreachable.
- Never use flags for access control or security decisions.

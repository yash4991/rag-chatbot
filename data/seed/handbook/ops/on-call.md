---
doc_id: HB-020
title: On-Call Guide
department: Engineering
acl_groups: [engineering]
updated_at: 2026-03-03
owner: SRE
---
# On-Call Guide

Every team that runs a production service has an on-call rotation in **OpsPager**.

## Rotation

- Rotations are weekly and hand over on **Monday at 10:00** local time, with a 15-minute handover call.
- Each rotation has a primary and a secondary. If the primary does not acknowledge a page, it goes to the secondary after 10 minutes, then to the engineering manager after another 10 minutes.
- Engineers join the rotation after 3 months, starting with two weeks shadowing.

## Response times

| Severity | Acknowledge within | Start working within |
| --- | --- | --- |
| SEV1 | 5 minutes | 15 minutes |
| SEV2 | 15 minutes | 30 minutes |
| SEV3 | Next business day | Next business day |

Severity levels are defined in [Incident severity levels](incident-severity.md).

## Compensation

On-call engineers receive an allowance of **300 USD per week** on rotation (primary or secondary), plus a day off in lieu after any night (22:00 to 07:00) with more than 2 hours of incident work.

## Escalation contacts

- Engineering escalation manager: Dana Whitfield, dana.whitfield@quillfield.example, +1 555 0123
- SRE lead: Tomasz Novak, tomasz.novak@quillfield.example, +1 555 0156

## Expectations

Keep your laptop and phone with you, stay within 15 minutes of an internet connection, and don't be on call while on leave. Swap shifts in OpsPager and tell your team in the team channel.

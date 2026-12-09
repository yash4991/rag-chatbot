---
doc_id: HB-021
title: Incident Severity Levels
department: Engineering
acl_groups: [engineering]
updated_at: 2026-01-22
owner: SRE
---
# Incident Severity Levels

These levels apply to production incidents (outages and degradations). Security incidents follow the Security Incident Response Policy (POL-SEC-002), which uses S1 to S4.

| Severity | Definition | Examples |
| --- | --- | --- |
| SEV1 | Critical: checkout or payments down for many customers, or data loss | Checkout error rate above 5% for 5 minutes; region unavailable |
| SEV2 | Major: important feature broken or badly degraded, no workaround | Refunds failing; order emails delayed more than 1 hour |
| SEV3 | Minor: degraded with a workaround, or affects few customers | Admin console slow; one warehouse sync stale |
| SEV4 | Cosmetic or internal-only | Typo in an email template; dashboard broken |

## Declaring an incident

Anyone can declare an incident:

```bash
qf incident declare --sev 2 --title "Refunds failing in eu-west"
```

This creates an incident Slack channel (`#inc-<number>`), pages the on-call engineer for the affected service, and starts the incident timeline.

## Roles

- **Incident commander:** runs the response and makes decisions. For SEV1, an engineering manager takes this role.
- **Communications lead:** posts status updates every 30 minutes (SEV1) or 60 minutes (SEV2) in #eng-announcements and on the status page.
- **Responders:** investigate and fix.

## Post-incident review

SEV1 and SEV2 incidents need a blameless post-incident review within **5 business days**, using the template in Confluence.

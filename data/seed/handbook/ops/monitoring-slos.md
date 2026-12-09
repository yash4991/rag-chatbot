---
doc_id: HB-025
title: Monitoring and SLOs
department: Engineering
acl_groups: [engineering]
updated_at: 2026-03-08
owner: SRE
---
# Monitoring and SLOs

## Tools

- **Prometheus** collects metrics; **Grafana** shows dashboards and sends alerts to OpsPager.
- **OpenTelemetry** traces every request across services; traces are kept for 7 days.
- Every service has a standard dashboard showing traffic, errors, latency and saturation.

## Service level objectives

| Service | Availability (monthly) | Latency |
| --- | --- | --- |
| auth-gateway | 99.95% | p95 under 100 ms |
| orders-service | 99.9% | p95 under 400 ms for checkout |
| payments-service | 99.9% | p95 under 1.5 s for authorisation |
| inventory-service | 99.9% | p95 under 150 ms |
| notification-service | 99.5% | 95% of emails sent within 2 minutes |

## Error budgets

An SLO of 99.9% gives an error budget of about **43 minutes** of downtime per month. If a service uses more than its monthly error budget, the team pauses feature work and spends the next sprint on reliability.

## Alerting rules

- Alert on symptoms customers notice (errors, latency), not on causes like CPU.
- Page only for problems that need action within an hour; everything else creates a ticket.
- Every alert must link to a runbook.
- Alerts that fire more than 5 times a week without action are reviewed in the weekly SRE meeting.
